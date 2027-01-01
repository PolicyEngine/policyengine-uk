from datetime import date
from fractions import Fraction
from math import floor

import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments
from policyengine_uk.utils.income_support_spells import income_periods
from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_rows
from policyengine_uk.utils.single_precision import (
    exact_pence,
    exact_weekly_pence,
    lower_bound,
    upper_bound,
    whole_pence,
)
from policyengine_uk.variables.gov.dwp.support_for_mortgage_interest._qualifying_benefit import (
    LOANS_BEGAN,
    gets_legacy_benefit,
    gets_universal_credit,
    income_above_guarantee,
    loan_payable_share,
    on_pension_credit_route,
)

# A whole number would turn a division into a rounded one, so nil is a fraction.
NIL = Fraction(0)


def lowest_whole_pence(stored):
    """The number of pence that a stored 32-bit debt stands for.

    Above £131,072 one stored number can stand for two whole numbers of pence.
    This takes the lower, so that insurance equal to the loan on the debt
    entered always covers the loan worked out here.
    """
    lowest = np.ceil(lower_bound(stored) * 100)
    whole = (lowest / 100).astype(np.float32) == stored
    return where(whole, lowest, exact_pence(stored))


def highest_whole_pence(stored):
    """A stored 32-bit payment to the nearest penny or, where it can stand for
    two whole numbers of pence, the higher."""
    return max_(whole_pence(stored), np.floor(upper_bound(stored) * 100))


def whole_days(share, days_in_year):
    """The number of days that a stored 32-bit share of the tax year stands for."""
    days = share.astype(np.float64) * days_in_year
    whole = (np.rint(days) / days_in_year).astype(np.float32) == share
    return where(whole, np.rint(days), days)


def as_fractions(amounts):
    """64-bit numbers as exact fractions, with an endless one as a very large one."""
    finite = np.nan_to_num(np.asarray(amounts, np.float64), posinf=1e15, neginf=-1e15)
    return np.frompyfunc(Fraction, 1, 1)(finite)


def published_decimal(value):
    """A parameter as the decimal that it is written as: 0.0366 is 366/10,000.

    A reform can lift a limit with an endless amount: a very large one here."""
    return Fraction(str(min(value, 1e15)))


def nearest_penny(pence):
    """Fractions of a penny to the nearest penny, and half a penny up."""
    rounded = np.frompyfunc(lambda x: floor(x + Fraction(1, 2)), 1, 1)(pence)
    return rounded.astype(np.float64)


def legacy_income_excess(benunit, period, parameters, available):
    """Reg 2: the income test must be the only reason for a nil award.

    JSA and ESA start with reported awards. Only the tariff income
    deducted from those reports can establish an excess in this model.
    """
    person = benunit.members
    member = person("is_claimant_or_partner", period)
    routes = {}
    for name, closed in (
        ("jsa", "person_legacy_benefits_closed"),
        ("esa", "esa_income_report_closed"),
    ):
        report = benunit.sum(
            member * ~person(closed, period) * person(name + "_income_reported", period)
        )
        excess = exact_pence(
            benunit(name + "_income_tariff_income", period)
        ) - exact_pence(report)
        qualifies = (
            available
            & (report > 0)
            & (excess >= 0)
            & benunit(name + "_income_eligible", period)
        )
        if name == "jsa":
            qualifies &= parameters(period).gov.dwp.JSA.income.active
        routes[name] = qualifies, excess
    return routes["jsa"], routes["esa"]


class support_for_mortgage_interest_loan(Variable):
    value_type = float
    entity = BenUnit
    label = "Support for Mortgage Interest loan"
    documentation = (
        "The loan that the Department for Work and Pensions (in Northern "
        "Ireland, the Department for Communities) offers towards mortgage "
        "interest in the year, if the family takes it up. It is normally paid "
        "to the lender, and the family repays it with interest when the home is "
        "sold or changes hands. It is a debt, so it is not income: no measure "
        "of household income, benefits or government spending counts it. "
        "The loan is the amount owed, up to £200,000 or £100,000, times the "
        "standard interest rate, less income above the legacy applicable amount "
        "or Pension Credit minimum guarantee, deductions for non-dependants (not on Universal Credit) and "
        "mortgage insurance payments (not on Pension Credit), for the part of "
        "the year after the waiting period. Each part of that period takes the "
        "standard interest rate in force then, with statutory pay and "
        "Maternity Allowance in their weeks, and other income and deductions "
        "spread evenly over the year. The year's loan is rounded once, to the "
        "nearest penny, with half a penny rounded up. Nil before 6 April 2018, "
        "when help with mortgage interest was part of the benefits instead: the "
        "model does not include that. "
        "Where Pension Credit also covers eligible housing costs, the loan "
        "and those costs share one deduction for non-dependants in proportion "
        "to their amounts before the deduction in each interest-rate period, "
        "unless another adult works 16 hours a week or more and also has leave "
        "pay or a reported Income Support, JSA or ESA award. "
        "Not modelled: loans for adaptations for a disabled person, which the "
        "limit leaves out, excess income beyond the tariff test on reported "
        "JSA and ESA awards, and the four "
        "weeks of payments after a return to work."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/2",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/3",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/8",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/10",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/11",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/13",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/14",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/14A",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/21",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/11",
        "https://www.legislation.gov.uk/ukpga/2016/7/section/18",
    )

    def formula(benunit, period, parameters):
        capital = max_(0, benunit("support_for_mortgage_interest_loan_capital", period))
        if not capital.any():
            return benunit.empty_array()
        year = period.start.year
        if year < LOANS_BEGAN:
            return benunit.empty_array()
        p = parameters(period).gov.dwp.support_for_mortgage_interest

        universal_credit = gets_universal_credit(benunit, period)
        legacy = gets_legacy_benefit(benunit, period)
        pension_credit = on_pension_credit_route(benunit, period)
        available = (capital > 0) & ~(universal_credit | pension_credit | legacy)
        (jsa, jsa_excess), (esa, esa_excess) = legacy_income_excess(
            benunit, period, parameters, available
        )
        # An existing claim is required, including for a nil award.
        support = (
            parameters(period).gov.dwp.income_support.active
            & benunit("would_claim_IS", period)
            & ~benunit("legacy_benefits_closed", period)
            & benunit("income_support_eligible", period)
            & ~universal_credit
            & ~pension_credit
            & (capital > 0)
        )
        amount = exact_pence(benunit("income_support_applicable_amount", period))
        income = exact_pence(benunit("income_support_applicable_income", period))
        paid = benunit("income_support", period)
        # Income Support that somebody entered is in payment, so no income is
        # above the applicable amount (step 4 of reg. 11(1)).
        entitlement = benunit("income_support_entitlement", period)
        entered = (paid > 0) & (
            is_supplied_input(benunit, "income_support", period, paid)
            | is_supplied_input(
                benunit, "income_support_entitlement", period, entitlement
            )
        )
        support &= (income >= amount) | (paid > 0)
        legacy = legacy | support | jsa | esa
        # Until 2 April 2023 reg. 3(4) refused the offer to a Universal Credit
        # claimant with any earned income, or whose partner had some.
        if not p.universal_credit_allows_earned_income:
            universal_credit = universal_credit & (
                benunit("uc_earned_income_before_work_allowance", period) == 0
            )

        # Only families with a debt and a qualifying benefit go further, and
        # their loan is worked out in exact fractions of a penny.
        entitled = universal_credit | legacy | pension_credit
        rows = np.flatnonzero(entitled & (capital > 0))
        loan = np.zeros(benunit.count)
        if not rows.size:
            return loan

        def exact(amounts):
            return as_fractions(amounts[rows])

        # Reg. 11(1), steps 3 and 4.
        limit = where(
            benunit("support_for_mortgage_interest_higher_limit_applies", period)[rows],
            published_decimal(p.capital_limit.higher),
            published_decimal(p.capital_limit.lower),
        )
        covered = np.minimum(exact(lowest_whole_pence(capital)), limit * 100)
        excess_income = where(
            pension_credit,
            max_(0, income_above_guarantee(benunit, period)),
            where(jsa, jsa_excess, where(esa, esa_excess, 0)),
        )
        # Reg. 14: only the loan's share where Pension Credit also covers costs.
        non_dependants = where(
            legacy | pension_credit,
            exact_weekly_pence(
                benunit(
                    "support_for_mortgage_interest_non_dependant_deductions", period
                )
            ),
            0,
        )
        deductions = exact(excess_income) + exact(non_dependants)

        # Reg. 8(1): the loan starts after the qualifying period. The months
        # already served are read in hundredths.
        served = exact(
            exact_pence(
                benunit("support_for_mortgage_interest_months_on_benefit", period)
            )
        )
        legacy_months = (
            published_decimal(p.qualifying_period.legacy_benefits)
            * MONTHS_IN_YEAR
            / WEEKS_IN_YEAR
        )
        # SI 2017/725 reg. 21(5) counts 273 days from the start of the older benefit,
        # whichever claim input says that the family is on Universal Credit now.
        person = benunit.members
        older = add(
            person,
            period,
            ["income_support_reported", "jsa_income_reported", "esa_income_reported"],
        )
        moved = (
            benunit.sum(older * person("is_claimant_or_partner", period)) > 0
        ) | benunit("in_receipt_of_income_support_jsa_ib_or_esa_ir", period)
        qualifying_period = where(
            (universal_credit & ~moved)[rows],
            published_decimal(p.qualifying_period.universal_credit),
            where((legacy | (universal_credit & moved))[rows], legacy_months, NIL),
        )
        wait = (
            np.maximum(NIL, qualifying_period - np.maximum(NIL, served) / 100)
            / MONTHS_IN_YEAR
        )
        # Income-related ESA ends part-way through 2026-27 for most claimants,
        # and the loan ends with it unless Universal Credit follows.
        days_in_year = (date(year + 1, 4, 6) - date(year, 4, 6)).days
        share = loan_payable_share(benunit, period, legacy)
        share = where(support | jsa, 1, share)
        payable_until = exact(whole_days(share, days_in_year)) / days_in_year

        # Reg. 13: each payment uses the standard rate in force at the time, so
        # a rate counts only for the part of the year when it was in force and
        # the loan was payable. Rates change at the start of a day.
        # Intersect each constant-income spell with the waiting period
        # and the dates of the standard interest rates (reg 11, step 4).
        periods = [(NIL, Fraction(1), deductions)]
        if support.any():
            periods = []
            for first, last, assessed in income_periods(benunit, period, parameters):
                excess = where(
                    support & ~entered, max_(0, exact_pence(assessed) - amount), 0
                )
                periods.append((exact(first), exact(last), deductions + exact(excess)))
        rates = parameters.gov.dwp.support_for_mortgage_interest.standard_interest_rate
        schedule = list(fiscal_year_segments({"standard_interest_rate": rates}, year))
        # Reg 14 applies to each payment before the nil floor. A single
        # rate already has its exact weekly deduction in non_dependants.
        by_rate = None
        if len(schedule) > 1 and pension_credit.any():
            from policyengine_uk.variables.gov.dwp.support_for_mortgage_interest.pension_credit_loan_deduction import (
                deduction_shares,
                joint_debt,
            )

            # An entered deduction holds for the whole year.
            shared = (
                pension_credit
                & (joint_debt(benunit, period, parameters) > 0)
                & ~supplied_rows(
                    benunit,
                    "support_for_mortgage_interest_non_dependant_deductions",
                    period,
                )
            )
            if shared.any() and (non_dependants[shared] > 0).any():
                by_rate = deduction_shares(benunit, period, parameters)
        payable = start = NIL
        for index, (rates, share) in enumerate(schedule):
            end = start + Fraction(round(share * days_in_year), days_in_year)
            interest = covered * published_decimal(rates.standard_interest_rate)
            if by_rate:
                _, _, part, income = by_rate[index]
                both = shared & (
                    benunit("pension_credit_eligible_housing_costs", period) > 0
                )
                adjusted = exact(where(both, income, excess_income) + whole_pence(part))
            for first, last, costs in periods:
                if by_rate:
                    costs = where(shared[rows], adjusted, costs)
                payable_share = np.maximum(
                    NIL,
                    np.minimum(last, np.minimum(end, payable_until))
                    - np.maximum(first, np.maximum(start, wait)),
                )
                payable = payable + payable_share * np.maximum(NIL, interest - costs)
            start = end

        # Reg. 14A. Insurance is paid in whole pence, so the year's loan is
        # rounded before it comes off, and only then. The Regulations have no
        # rule for a fraction of a penny. Half a penny goes up, as it does for
        # Universal Credit (UC Regs 2013 reg. 6(1)).
        insurance = where(
            pension_credit,
            0,
            max_(
                0,
                highest_whole_pence(
                    benunit("support_for_mortgage_interest_insurance_payments", period)
                ),
            ),
        )
        loan[rows] = max_(0, nearest_penny(payable) - insurance[rows]) / 100
        return loan
