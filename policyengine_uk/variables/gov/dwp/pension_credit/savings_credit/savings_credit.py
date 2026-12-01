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
        income = benunit("savings_credit_income", period)
        sc = parameters(period).gov.dwp.pension_credit.savings_credit
        relation_type = benunit("relation_type", period)
        threshold = sc.threshold[relation_type]
        minimum_guarantee = benunit("minimum_guarantee", period)
        standard_minimum_guarantee = benunit("standard_minimum_guarantee", period)
        claimant_income = benunit("pension_credit_income", period)

        def weekly(amount):
            # Restore annual cash precision after Core stores amounts as float32.
            return np.round(amount.astype(np.float64), 2) / WEEKS_IN_YEAR

        # Cash maxima round to the nearest penny. Regulation 7(4) rounds
        # a fractional penny of amount A up and a fractional penny of B down.
        # Round away floating-point noise before taking whole pennies.
        cap = (
            100
            * sc.rate.phase_in
            * max_(weekly(standard_minimum_guarantee) - threshold, 0)
        )
        amount_a = 100 * sc.rate.phase_in * max_(weekly(income) - threshold, 0)
        amount_b = (
            100
            * sc.rate.phase_out
            * max_(weekly(claimant_income) - weekly(minimum_guarantee), 0)
        )
        maximum_pence = np.floor(np.round(cap, 8) + 0.5)
        amount_a_pence = min_(maximum_pence, np.ceil(np.round(amount_a, 8)))
        amount_b_pence = np.floor(np.round(amount_b, 8))
        eligible = benunit("is_savings_credit_eligible", period)
        return (
            max_(0, amount_a_pence - amount_b_pence) * (WEEKS_IN_YEAR / 100) * eligible
        )
