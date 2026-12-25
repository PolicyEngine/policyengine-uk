from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_assessment_periods import assessment_period_values
from policyengine_uk.variables.gov.dwp.universal_credit.income.uc_earned_income import (
    uc_earned_income_by_assessment_period,
)


def uc_taper_rate(benunit, period, parameters):
    """The taper on the year's earned income above the work allowance.

    Where the rate changed in the year, each assessment period's rate counts
    in proportion to the earned income above that period's work allowance,
    with the year's earnings spread evenly.
    """
    annual = parameters(period).gov.dwp.universal_credit.means_test.reduction_rate
    rates = assessment_period_values(
        benunit, period, annual, "means_test.reduction_rate"
    )
    if len(set(rates)) == 1:
        return rates[0]
    excesses = uc_earned_income_by_assessment_period(benunit, period, parameters)
    total = sum(excesses)
    tapered = sum(rate * excess for rate, excess in zip(rates, excesses))
    average = sum(rates) / len(rates)
    return where(total > 0, tapered / where(total > 0, total, 1), average)


class uc_income_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "reduction from income for Universal Credit"
    documentation = (
        "The taper on earned income above the work allowance, plus all "
        "unearned income, up to the maximum amount (regulation 22). In "
        "2021-22 the taper is 63% for seven assessment periods and 55% for "
        "the five that end on or after 24 November 2021, with the year's "
        "earnings spread evenly. The model tests the whole year's income "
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
        earned_income = benunit("uc_earned_income", period)
        earned_income_reduction = (
            uc_taper_rate(benunit, period, parameters) * earned_income
        )
        unearned_income_reduction = benunit("uc_unearned_income", period)
        maximum_credit = benunit("uc_maximum_amount", period)
        total_reduction = earned_income_reduction + unearned_income_reduction
        return min_(
            maximum_credit,
            total_reduction,
        )
