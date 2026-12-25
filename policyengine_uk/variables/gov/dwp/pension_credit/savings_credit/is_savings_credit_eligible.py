from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.pension_credit.savings_credit.savings_credit_income import (
    savings_credit_incomes,
)


class is_savings_credit_eligible(Variable):
    label = "Eligible for Savings Credit"
    entity = BenUnit
    definition_period = YEAR
    value_type = bool
    reference = "https://www.legislation.gov.uk/ukpga/2002/16/section/3"

    def formula(benunit, period, parameters):
        # The claimant or partner must have reached SPA before the cutoff year.
        has_pre_cutoff_spa_member = benunit.any(
            benunit.members("is_claimant_or_partner", period)
            & benunit.members("meets_savings_credit_age_requirement", period)
        )
        _, qualifying, margin = savings_credit_incomes(benunit, period, parameters)
        sc = parameters(period).gov.dwp.pension_credit.savings_credit
        relation_type = benunit("relation_type", period)
        threshold = 100 * sc.threshold[relation_type] * WEEKS_IN_YEAR
        meets_income_threshold = qualifying > threshold + margin
        return has_pre_cutoff_spa_member & meets_income_threshold
