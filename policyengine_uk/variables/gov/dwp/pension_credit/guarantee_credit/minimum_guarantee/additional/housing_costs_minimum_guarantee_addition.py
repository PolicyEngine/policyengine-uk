from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_pence
from policyengine_uk.variables.gov.dwp.support_for_mortgage_interest.pension_credit_loan_deduction import (
    deduction_shares,
)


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
        "same home with eligible costs or qualifying mortgage debt share each "
        "deduction by costs plus capped interest. The addition averages the "
        "non-negative balances over the year's interest-rate periods."
    )

    def formula(benunit, period, parameters):
        costs = max_(0, benunit("pension_credit_eligible_housing_costs", period))
        if not costs.any():
            return costs
        # Paragraph 15: a fraction of a penny a week counts as a penny.
        weekly_cost_pence = np.ceil(exact_pence(costs) / WEEKS_IN_YEAR)
        rounded_costs = weekly_cost_pence * WEEKS_IN_YEAR / 100
        # Paragraph 14(2A) leaves only the balance after the loan deduction.
        return sum(
            weight * max_(0, rounded_costs - (total - loan_share))
            for weight, total, loan_share, _ in deduction_shares(
                benunit, period, parameters
            )
        )
