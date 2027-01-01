from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import occupied_value
from policyengine_uk.utils.income_support_spells import (
    counts_maternity_allowance,
    income_periods,
    statutory_pay_weeks,
)


class income_support_entitlement(Variable):
    label = "IS entitlement"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula(benunit, period, parameters):
        amount = benunit("income_support_applicable_amount", period)
        income = benunit("income_support_applicable_income", period)
        eligible = benunit("income_support_eligible", period)
        rate = parameters(period).gov.dwp.income_support.means_test.withdrawal_rate
        award = max_(0, amount - rate * income)
        # Regs 29, 31 and 32. A payment can exhaust the award only in
        # its own weeks. Treat other income as uniform over the year.
        person = benunit.members
        maternity = max_(0, person("maternity_allowance", period)) * person(
            "is_claimant_or_partner", period
        )
        weeks = person("maternity_allowance_weeks", period)
        if (weeks < 0).any() and period.start.year >= 2015:
            pay = parameters(
                period
            ).gov.dwp.tax_credits.means_test.statutory_parental_pay
            # More than 39 flat-rate weeks implies multiple claims. Above
            # 52 weeks retain the annual calculation, as for invalid inputs.
            estimated = maternity / max_(pay.weekly_rate, 0.01)
            weeks = where(weeks == -1, estimated, weeks)
        # If both adults receive it, assume their spells end together.
        # Outside the shorter spell only the longer payment can count.
        weeks = where((weeks > 0) & (weeks < WEEKS_IN_YEAR), weeks, WEEKS_IN_YEAR)
        longest = occupied_value(benunit, benunit.max(where(maternity > 0, weeks, 0)))
        shortest = occupied_value(
            benunit,
            benunit.min(where(maternity > 0, weeks, WEEKS_IN_YEAR)),
            WEEKS_IN_YEAR,
        )
        partial = shortest < WEEKS_IN_YEAR
        other_income = max_(0, income - benunit.sum(maternity))
        before_maternity = max_(0, amount - rate * other_income)
        unpaid_award = before_maternity * (1 - longest / WEEKS_IN_YEAR)
        longer_payment = benunit.sum(
            where(weeks > benunit.project(shortest), maternity, 0)
        )
        single_weeks = max_(0, longest - shortest)
        unpaid_award += single_weeks * max_(
            0,
            before_maternity / WEEKS_IN_YEAR - rate * longer_payment / max_(1, longest),
        )
        # Retain the original calculation for families with no newly
        # timed payment, including estimates from annual MA alone.
        timed = (
            (maternity > 0)
            & (person("maternity_allowance_weeks", period) > 0)
            & (person("carers_allowance", period) > 0)
        )
        for name in ("statutory_maternity_pay", "statutory_paternity_pay"):
            duration = statutory_pay_weeks(person, name, period)
            timed |= (person(name + "_received", period) > 0) & (
                (duration > 0) & (duration < WEEKS_IN_YEAR)
            )
        split = benunit.any(timed & person("is_claimant_or_partner", period))
        if split.any():
            total = benunit.empty_array()
            for start, end, current in income_periods(benunit, period, parameters):
                total += (end - start) * max_(0, amount - rate * current)
            award = where(split, total, award)
            partial &= ~split
        return (
            where(
                partial & counts_maternity_allowance(benunit, period),
                max_(award, unpaid_award),
                award,
            )
            * eligible
        )
