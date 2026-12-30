from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_pence


class housing_costs_minimum_guarantee_addition(Variable):
    label = "Housing costs addition to the Pension Credit minimum guarantee"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/6",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/II",
    )
    documentation = (
        "The eligible housing costs entered for the family, less a deduction for "
        "each adult non-dependant who lives with it (State Pension Credit "
        "Regulations 2002, Schedule II, paragraphs 1, 13 and 14). Families in the "
        "same home that each enter costs are joint occupiers: they bring no "
        "deduction for each other and share the deductions for the others by "
        "their costs."
    )

    def formula(benunit, period, parameters):
        costs = max_(0, benunit("pension_credit_eligible_housing_costs", period))
        if not costs.any():
            return costs
        # Paragraph 15: a fraction of a penny a week counts as a penny.
        weekly_cost_pence = np.ceil(exact_pence(costs) / WEEKS_IN_YEAR)
        rounded_costs = weekly_cost_pence * WEEKS_IN_YEAR / 100
        # Paragraph 14(2A) leaves only the balance after the loan deduction.
        deduction = benunit("pension_credit_housing_costs_deduction", period)
        loan_share = exact_pence(benunit("pension_credit_loan_deduction", period)) / 100
        return max_(0, rounded_costs - (deduction - loan_share))
