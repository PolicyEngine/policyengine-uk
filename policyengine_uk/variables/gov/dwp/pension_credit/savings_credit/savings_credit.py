from policyengine_uk.model_api import *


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
        "later to total Pension Credit entitlement; a positive component does "
        "not by itself establish an award in payment."
    )
    defined_for = "is_pension_credit_eligible"

    def formula(benunit, period, parameters):
        income = benunit("savings_credit_income", period).astype(np.float64)
        sc = parameters(period).gov.dwp.pension_credit.savings_credit
        relation_type = benunit("relation_type", period)
        threshold = sc.threshold[relation_type].astype(np.float64) * WEEKS_IN_YEAR
        minimum_guarantee = benunit("minimum_guarantee", period)
        standard_minimum_guarantee = benunit("standard_minimum_guarantee", period)
        claimant_income = benunit("pension_credit_income", period).astype(np.float64)
        income_over_threshold = max_(income - threshold, 0)
        income_over_mg = max_(claimant_income - minimum_guarantee, 0)
        maximum_savings_credit = sc.rate.phase_in * max_(
            standard_minimum_guarantee - threshold, 0
        )
        phased_in_sc = min_(
            maximum_savings_credit, sc.rate.phase_in * income_over_threshold
        )
        sc_reduction = sc.rate.phase_out * income_over_mg
        eligible = benunit("is_savings_credit_eligible", period)
        # Regulation 7(4) rounds weekly amount A up and amount B down.
        # Remove float32 noise from annual inputs before rounding to whole pence.
        pence_per_annual_pound = 100 / WEEKS_IN_YEAR
        amount_a = np.ceil(np.round(phased_in_sc * pence_per_annual_pound, 2))
        amount_b = np.floor(np.round(sc_reduction * pence_per_annual_pound, 2))
        return max_(0, amount_a - amount_b) / pence_per_annual_pound * eligible
