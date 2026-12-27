from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.utils.uc_assessment_periods import (
    FIRST_YEAR,
    assessment_period_values,
    award_is_entered,
)
from policyengine_uk.variables.gov.dwp.universal_credit.income.uc_earned_income import (
    pence,
    uc_earned_income_by_assessment_period,
)


def reductions_by_assessment_period(benunit, period, parameters, rates):
    """The taper's reduction in each assessment period, before unearned income,
    in whole pence.

    The periods share the year's uc_earned_income, supplied or calculated, as
    the earned income above their own work allowances does.
    """
    earned = benunit("uc_earned_income", period)
    excesses = uc_earned_income_by_assessment_period(benunit, period, parameters)
    total = sum(excesses)
    shares = [
        pence(
            where(
                total > 0,
                earned * excess / where(total > 0, total, 1),
                earned / len(excesses),
            )
        )
        for excess in excesses
    ]
    # Whole numbers throughout, so that 55% of 2,323.10, or 1,277.705, is
    # 1,277.71 and never a hair below the half penny.
    millionths = [round(float(rate) * 1_000_000) for rate in rates]
    return [
        (2 * share.astype(np.int64) * rate + 1_000_000) // 2_000_000
        for rate, share in zip(millionths, shares)
    ]


def maximum_at_the_years_rates(benunit, period):
    """The year's maximum amount with its own rates in every assessment period,
    and what the first loses because it has last year's."""
    maximum = benunit("uc_maximum_amount", period)
    april = benunit("uc_april_rates_adjustment", period).astype(float)
    if is_supplied_input(benunit, "uc_maximum_amount", period, maximum):
        april = 0 * april
    return maximum - april, april


def maximum_by_assessment_period(benunit, period, parameters):
    """The year's maximum amount in each assessment period, in whole pence. A
    temporary increase of the standard allowance is in the first periods only,
    as in uc_standard_allowance, and the first has last year's rates, as in
    uc_april_rates_adjustment; the rest is the same in each."""
    maximum, april = maximum_at_the_years_rates(benunit, period)
    increase = parameters(
        period
    ).gov.dwp.universal_credit.standard_allowance.temporary_increase
    temporary = min_(maximum, increase.amount * increase.months)
    return [
        pence(
            (maximum - temporary) / MONTHS_IN_YEAR
            + (temporary / increase.months if number < increase.months else 0)
            + (april if number == 0 else 0)
        )
        for number in range(MONTHS_IN_YEAR)
    ]


def tested_period_by_period(benunit, period, parameters):
    """The maximum amount and what income leaves of it, the award, in each
    assessment period, as pairs in whole pence, or None in a year whose rules
    and maximum amount stay the same throughout, in one before the model has
    them, and where the award is an input.

    The earnings, the deduction and the maximum amount are each rounded to the
    penny before the next step, so a period in which income reaches the
    maximum amount leaves exactly nothing.
    """
    if period.start.year < FIRST_YEAR:
        return None
    p = parameters(period).gov.dwp.universal_credit
    rates = assessment_period_values(
        benunit, period, p.means_test.reduction_rate, "means_test.reduction_rate"
    )
    increase = p.standard_allowance.temporary_increase
    if len(set(rates)) == 1 and increase.months in (0, MONTHS_IN_YEAR):
        return None
    if award_is_entered(benunit, period):
        return None
    unearned = pence(benunit("uc_unearned_income", period) / MONTHS_IN_YEAR)
    return [
        (maximum, max_(maximum - reduction - unearned, 0))
        for maximum, reduction in zip(
            maximum_by_assessment_period(benunit, period, parameters),
            reductions_by_assessment_period(benunit, period, parameters, rates),
        )
    ]


def tested_on_the_year(benunit, period, parameters):
    """A twelfth of the year's maximum amount and of what the year's income leaves
    of it, in pounds: the one test that other years have."""
    p = parameters(period).gov.dwp.universal_credit
    maximum = maximum_at_the_years_rates(benunit, period)[0] / MONTHS_IN_YEAR
    allowance = benunit("is_uc_work_allowance_eligible", period) * where(
        benunit("uc_housing_costs_element", period) > 0,
        p.means_test.work_allowance.with_housing,
        p.means_test.work_allowance.without_housing,
    )
    earned = benunit("uc_earned_income_before_work_allowance", period) / MONTHS_IN_YEAR
    taken = p.means_test.reduction_rate * max_(earned - allowance, 0) + (
        benunit("uc_unearned_income", period) / MONTHS_IN_YEAR
    )
    return maximum, max_(maximum - taken, 0)


def assessment_periods(benunit, period, parameters):
    """tested_period_by_period, but with one test for the whole year for the
    families of uc_counts_the_whole_year."""
    periods = tested_period_by_period(benunit, period, parameters)
    if periods is None:
        return None
    by_the_year = benunit("uc_counts_the_whole_year", period)
    if not by_the_year.any():
        return periods
    maximum, award = tested_on_the_year(benunit, period, parameters)
    return [
        (
            where(by_the_year, maximum * 100, most),
            where(by_the_year, award * 100, left),
        )
        for most, left in periods
    ]


class uc_income_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "reduction from income for Universal Credit"
    documentation = (
        "The taper on earned income above the work allowance, plus all "
        "unearned income, up to the maximum amount (regulation 22). In "
        "2021-22 the taper is 63% for seven assessment periods and 55% for "
        "the five that end on or after 24 November 2021, with the year's "
        "income spread evenly and the £20 uplift in the maximum amount of the "
        "first six periods only. The first period has the rates of 2020-21. "
        "Each period is tested on its own, in whole pence. In other years, and "
        "where the award is an input, the whole year's income is tested against "
        "the whole year's maximum amount. So it is for the families whose Council "
        "Tax Reduction the model can't follow through that year "
        "(uc_counts_the_whole_year)."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "is_uc_eligible"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/22",
        "https://www.legislation.gov.uk/uksi/2021/162/article/33/made",
        "https://www.legislation.gov.uk/uksi/2021/1283/made",
        "https://www.legislation.gov.uk/nisr/2021/302/made",
    )

    def formula(benunit, period, parameters):
        maximum_credit = benunit("uc_maximum_amount", period)
        # Regulation 22 tests each assessment period, so earnings that leave
        # nothing before the change can leave an award after it, and a reform
        # that keeps one taper all year still meets two maximum amounts.
        periods = assessment_periods(benunit, period, parameters)
        if periods is not None:
            award = sum(award for _, award in periods) / 100
            # A maximum amount with parts of a penny a month can come below
            # its twelve rounded amounts. That isn't a negative reduction.
            return max_(maximum_credit - award, 0)
        rate = parameters(period).gov.dwp.universal_credit.means_test.reduction_rate
        earned_income = benunit("uc_earned_income", period)
        unearned_income = benunit("uc_unearned_income", period)
        return min_(maximum_credit, rate * earned_income + unearned_income)
