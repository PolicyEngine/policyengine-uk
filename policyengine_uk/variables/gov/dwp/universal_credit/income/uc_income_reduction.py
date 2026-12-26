from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_assessment_periods import assessment_period_values
from policyengine_uk.variables.gov.dwp.universal_credit.income.uc_earned_income import (
    uc_earned_income_by_assessment_period,
)


def reductions_by_assessment_period(benunit, period, parameters, rates):
    """The taper's reduction in each assessment period, before unearned income.

    The periods share the year's uc_earned_income, supplied or calculated, as
    the earned income above their own work allowances does.
    """
    earned = benunit("uc_earned_income", period)
    excesses = uc_earned_income_by_assessment_period(benunit, period, parameters)
    total = sum(excesses)
    return [
        rate
        * where(
            total > 0,
            earned * excess / where(total > 0, total, 1),
            earned / len(excesses),
        )
        for rate, excess in zip(rates, excesses)
    ]


def maximum_by_assessment_period(benunit, period, parameters):
    """The year's maximum amount in each assessment period. A temporary
    increase of the standard allowance is in the first periods only, as in
    uc_standard_allowance; the rest is the same in each."""
    maximum = benunit("uc_maximum_amount", period)
    increase = parameters(
        period
    ).gov.dwp.universal_credit.standard_allowance.temporary_increase
    temporary = min_(maximum, increase.amount * increase.months)
    return [
        (maximum - temporary) / MONTHS_IN_YEAR
        + (temporary / increase.months if number < increase.months else 0)
        for number in range(MONTHS_IN_YEAR)
    ]


def pence(amount):
    """Whole pence; half a penny or more counts as a penny (reg. 6(1); in
    Northern Ireland reg. 7(1) of SR 2016/216)."""
    return np.floor(np.asarray(amount, dtype=float) * 100 + 0.5)


def awards_by_assessment_period(benunit, period, parameters):
    """What income leaves of the maximum amount in each assessment period, or
    None in a year whose rules and maximum amount stay the same throughout.

    A period in which income reaches the maximum amount to the penny leaves
    exactly nothing, so that no award of 0.001 opens or closes other help.
    """
    p = parameters(period).gov.dwp.universal_credit
    rates = assessment_period_values(
        benunit, period, p.means_test.reduction_rate, "means_test.reduction_rate"
    )
    increase = p.standard_allowance.temporary_increase
    if len(set(rates)) == 1 and increase.months in (0, MONTHS_IN_YEAR):
        return None
    unearned = benunit("uc_unearned_income", period) / MONTHS_IN_YEAR
    return [
        where(
            pence(reduction + unearned) >= pence(maximum),
            0,
            maximum - (reduction + unearned),
        )
        for maximum, reduction in zip(
            maximum_by_assessment_period(benunit, period, parameters),
            reductions_by_assessment_period(benunit, period, parameters, rates),
        )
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
        "first six periods only, and each period is tested "
        "on its own. In other years the whole year's income is tested "
        "against the whole year's maximum amount."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "is_uc_eligible"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/22",
        "https://www.legislation.gov.uk/uksi/2021/1283/made",
        "https://www.legislation.gov.uk/nisr/2021/302/made",
    )

    def formula(benunit, period, parameters):
        maximum_credit = benunit("uc_maximum_amount", period)
        # Regulation 22 tests each assessment period, so earnings that leave
        # nothing before the change can leave an award after it, and a reform
        # that keeps one taper all year still meets two maximum amounts.
        awards = awards_by_assessment_period(benunit, period, parameters)
        if awards is not None:
            return maximum_credit - sum(awards)
        rate = parameters(period).gov.dwp.universal_credit.means_test.reduction_rate
        earned_income = benunit("uc_earned_income", period)
        unearned_income = benunit("uc_unearned_income", period)
        return min_(maximum_credit, rate * earned_income + unearned_income)
