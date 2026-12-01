import numpy as np

from policyengine_uk.model_api import *


_DAY = np.timedelta64(1, "D")
_WEEK = np.timedelta64(7, "D")
_MONTH = np.timedelta64(1, "M")
_UNSPECIFIED_DATE = np.datetime64("9999-01-01")


def _assessment_period_starts(day, fiscal_start, fiscal_end):
    # Include the period that can end in the first five days of April.
    months = np.arange(
        fiscal_start.astype("datetime64[M]") - _MONTH,
        fiscal_end.astype("datetime64[M]") + _MONTH,
        _MONTH,
    )[:, None]
    month_start = months.astype("datetime64[D]")
    days_in_month = ((months + _MONTH).astype("datetime64[D]") - month_start) // _DAY
    february = months.astype(int) % 12 == 1
    # A cycle beginning on the 29th or 30th uses February's penultimate day.
    start_day = where(
        february & ((day == 29) | (day == 30)),
        days_in_month - 1,
        min_(day, days_in_month),
    )
    return month_start + (start_day - 1) * _DAY


def _weekly_calculations(first, start, stop):
    # Count the weekly dates in the half-open interval and on or after first.
    before_start = max_(0, (start - first - _DAY) // _WEEK + 1)
    before_stop = max_(0, (stop - first - _DAY) // _WEEK + 1)
    return max_(0, before_stop - before_start)


def _dated_rates(schedule, start, stop):
    boundaries = [start]
    for value in reversed(schedule.values_list):
        effective_date = np.datetime64(value.instant_str)
        if start < effective_date < stop:
            boundaries.append(effective_date)
    for first, last in zip(boundaries, [*boundaries[1:], stop]):
        yield first, last, schedule(str(first))


class support_for_mortgage_interest(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Support for Mortgage Interest loan"
    documentation = (
        "Annual estimate of new lending on qualifying loans for an owner-occupier "
        "who receives a qualifying benefit or meets the conditions for a nil "
        "legacy benefit or Pension Credit award. The estimate applies rates "
        "on the supplied weekly or monthly calculation schedule and otherwise "
        "uses a day-weighted projection from the start of the tax year. "
        "It assumes acceptance, security and information conditions are met. "
        "It excludes alternative finance, case-specific deductions and repayment."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/2026-04-06",
        "https://www.legislation.gov.uk/uksi/2023/226/regulation/2/made",
        "https://www.legislation.gov.uk/nisr/2017/176/2026-04-06",
        "https://www.gov.uk/support-for-mortgage-interest/what-youll-get",
    )

    def formula_2024(benunit, period, parameters):
        dwp = parameters(period).gov.dwp
        p = dwp.support_for_mortgage_interest
        tenure = benunit("benunit_tenure_type", period)
        owner = (tenure == tenure.possible_values.OWNED_WITH_MORTGAGE) | (
            tenure == tenure.possible_values.OWNED_OUTRIGHT
        )

        uc = benunit("universal_credit", period) > 0
        pc = benunit("pension_credit", period) > 0
        legacy = benunit("in_receipt_of_income_support_jsa_ib_or_esa_ir", period)
        full_legacy = (benunit("income_support", period) > 0) | (
            benunit("claimant_or_partner_jsa_income", period) > 0
        )
        waived = benunit("smi_waiting_period_waived", period)
        uc_wait = (
            benunit("smi_completed_uc_assessment_periods", period)
            >= p.uc_qualifying_assessment_periods
        )
        legacy_wait = (
            benunit("smi_completed_legacy_benefit_weeks", period)
            >= p.legacy_qualifying_weeks
        )

        refused = benunit("smi_claim_refused_due_to_income", period)
        claim = refused.possible_values
        pc_excess = benunit("pension_credit_income", period) - benunit(
            "minimum_guarantee", period
        )
        legacy_excess = benunit("smi_legacy_excess_income", period)
        nil_pc = (refused == claim.PENSION_CREDIT) & (pc_excess >= 0)
        nil_full_legacy = (
            ((refused == claim.INCOME_SUPPORT) & dwp.income_support.active)
            | ((refused == claim.INCOME_BASED_JSA) & dwp.JSA.income.active)
        ) & (legacy_excess >= 0)
        nil_legacy = ~legacy & (
            nil_full_legacy
            | ((refused == claim.INCOME_RELATED_ESA) & (legacy_excess >= 0))
        )
        weekly_first = benunit("smi_first_weekly_calculation_date", period)
        weekly_dated = weekly_first < _UNSPECIFIED_DATE
        legacy_qualifies = (legacy | nil_legacy) & (legacy_wait | waived | weekly_dated)
        pc_route = pc | nil_pc
        weekly_qualifies = pc_route | legacy_qualifies
        weekly_excess = where(
            pc_route, max_(0, pc_excess), where(nil_legacy, legacy_excess, 0)
        )

        balance = max_(0, benunit("smi_qualifying_loan_balance", period))
        adaptations = max_(0, benunit("smi_qualifying_adaptation_loan_balance", period))
        modified = benunit("smi_modified_rules_apply", period)
        weekly_cap = where(modified, p.higher_capital_limit, p.lower_capital_limit)
        weekly_capital = min_(balance, weekly_cap) + adaptations
        uc_capital = min_(balance, p.higher_capital_limit) + adaptations

        year = period.start.year
        fiscal_start = np.datetime64(date(year, 4, 6))
        fiscal_end = np.datetime64(date(year + 1, 4, 6))
        fiscal_days = (fiscal_end - fiscal_start) // _DAY
        person = benunit.members
        esa_share = benunit.max(
            where(
                person("is_claimant_or_partner", period),
                person("esa_income_payable_share", period),
                0,
            )
        )
        esa_end = fiscal_start + np.rint(esa_share * fiscal_days).astype(
            "timedelta64[D]"
        )
        weekly_end = where(
            pc_route | full_legacy | nil_full_legacy, fiscal_end, esa_end
        )

        uc_first = benunit("smi_first_uc_assessment_period_start", period)
        uc_last = benunit("smi_last_uc_assessment_period_end", period)
        uc_dated = uc & (uc_first < _UNSPECIFIED_DATE) & (uc_first <= uc_last)
        uc_undated = uc & (uc_wait | waived) & (uc_first == _UNSPECIFIED_DATE)
        # End the weekly route at the start of the first payable UC period.
        weekly_end = min_(
            weekly_end,
            where(uc_dated, uc_first, where(uc_undated, fiscal_start, fiscal_end)),
        )
        uc_day = benunit("smi_uc_assessment_period_start_day", period)
        uc_day = where(
            (uc_day >= 1) & (uc_day <= 31),
            uc_day,
            (uc_first - uc_first.astype("datetime64[M]")) // _DAY + 1,
        )
        uc_starts = _assessment_period_starts(uc_day, fiscal_start, fiscal_end)
        uc_calculation_dates = uc_starts[1:] - _DAY
        uc_payable = (
            uc_dated & (uc_starts[:-1] >= uc_first) & (uc_calculation_dates <= uc_last)
        )

        # Read the raw schedule to retain rate changes within the tax year.
        raw_parameters = benunit.simulation.tax_benefit_system.parameters
        schedule = (
            raw_parameters.gov.dwp.support_for_mortgage_interest.standard_interest_rate
        )
        annual_loan = benunit.empty_array()
        for start, stop, rate in _dated_rates(schedule, fiscal_start, fiscal_end):
            uc_calculations = np.sum(
                uc_payable
                & (uc_calculation_dates >= start)
                & (uc_calculation_dates < stop),
                axis=0,
            )
            uc_share = where(
                uc_undated, ((stop - start) // _DAY) / fiscal_days, uc_calculations / 12
            )

            weekly_stop = min_(stop, weekly_end)
            weekly_share = where(
                weekly_dated,
                _weekly_calculations(weekly_first, start, weekly_stop) / WEEKS_IN_YEAR,
                max_(0, (weekly_stop - start) // _DAY) / fiscal_days,
            )
            # A nil claim qualifies only while the interest exceeds its excess income.
            weekly_amount = max_(0, weekly_capital * rate - weekly_excess)
            annual_loan += (
                uc_capital * rate * uc_share
                + weekly_amount * weekly_share * weekly_qualifies
            )
        return annual_loan * owner
