from policyengine_uk.model_api import *
from policyengine_uk.utils.pension_credit import round_pence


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
        "https://www.legislation.gov.uk/uksi/2019/37/article/4",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/7",
        "https://www.legislation.gov.uk/nisr/2003/28/regulation/7",
    )
    documentation = (
        "The computed savings credit element of State Pension Credit, zero unless "
        "the benefit unit meets the shared Pension Credit entitlement conditions. "
        "The formula rounds weekly amounts A and B in the claimant’s favour. "
        "An explicitly supplied input overrides the computed component. The "
        "component is calculated before Pension Credit take-up, which applies "
        "later to total Pension Credit entitlement; a positive component does "
        "not by itself establish an award in payment."
    )
    defined_for = "is_pension_credit_eligible"

    def formula(benunit, period, parameters):
        sc = parameters(period).gov.dwp.pension_credit.savings_credit
        relation_type = benunit("relation_type", period)
        threshold = sc.threshold[relation_type] * WEEKS_IN_YEAR
        qualifying_income = benunit("savings_credit_income", period)
        standard_minimum_guarantee = benunit("standard_minimum_guarantee", period)
        minimum_guarantee = benunit("minimum_guarantee", period)
        claimant_income = benunit("pension_credit_income", period)

        # Section 3(4) caps amount A at the maximum Savings Credit.
        capped_income = min_(qualifying_income, standard_minimum_guarantee)
        pence_per_annual_pound = 100 / WEEKS_IN_YEAR
        phase_in = sc.rate.phase_in * pence_per_annual_pound
        phase_out = sc.rate.phase_out * pence_per_annual_pound
        amount_a = phase_in * max_(capped_income - threshold, 0)
        amount_b = phase_out * max_(claimant_income - minimum_guarantee, 0)

        # Regulation 7(4) rounds weekly amounts before the entitlement comparison.
        amount_a = round_pence(amount_a, up=True)
        amount_b = round_pence(amount_b, up=False)
        eligible = benunit("is_savings_credit_eligible", period)
        return max_(0, amount_a - amount_b) / pence_per_annual_pound * eligible
