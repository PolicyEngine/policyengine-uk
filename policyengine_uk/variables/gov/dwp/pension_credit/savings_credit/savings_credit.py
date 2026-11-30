from policyengine_uk.model_api import *


def savings_credit_amount(benunit, period, parameters):
    """Calculate the annual amount after the section 3 taper."""
    income = benunit("savings_credit_income", period)
    sc = parameters(period).gov.dwp.pension_credit.savings_credit
    relation_type = benunit("relation_type", period)
    threshold = sc.threshold[relation_type] * WEEKS_IN_YEAR
    minimum_guarantee = benunit("minimum_guarantee", period)
    standard_minimum_guarantee = benunit("standard_minimum_guarantee", period)
    claimant_income = benunit("pension_credit_income", period)
    income_over_threshold = max_(income - threshold, 0)
    income_over_mg = max_(claimant_income - minimum_guarantee, 0)
    maximum_savings_credit = sc.rate.phase_in * max_(
        standard_minimum_guarantee - threshold, 0
    )
    phased_in_sc = min_(
        maximum_savings_credit, sc.rate.phase_in * income_over_threshold
    )
    sc_reduction = sc.rate.phase_out * income_over_mg
    return max_(0, phased_in_sc - sc_reduction)


class savings_credit(Variable):
    label = "Savings Credit"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/1",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/3",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/4",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/7",
        "https://www.legislation.gov.uk/uksi/2019/37/article/4",
    )
    documentation = (
        "The computed savings credit element of State Pension Credit, zero unless "
        "the benefit unit meets the shared Pension Credit entitlement conditions. "
        "An explicitly supplied input overrides the computed component. The "
        "component is calculated before Pension Credit take-up, which applies "
        "later to total Pension Credit entitlement. The formula uses annual "
        "equivalents and retains fractional pennies. Regulation 7(4) rounds "
        "the weekly calculation in the claimant’s favour."
    )
    defined_for = "is_pension_credit_eligible"

    def formula(benunit, period, parameters):
        amount = savings_credit_amount(benunit, period, parameters)
        eligible = benunit("is_savings_credit_eligible", period)
        return amount * eligible
