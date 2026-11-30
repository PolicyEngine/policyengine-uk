from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.pension_credit.savings_credit.savings_credit import (
    savings_credit_amount,
)


class is_savings_credit_eligible(Variable):
    label = "Eligible for Savings Credit"
    entity = BenUnit
    definition_period = YEAR
    value_type = bool
    reference = "https://www.legislation.gov.uk/ukpga/2002/16/section/3"

    def formula(benunit, period, parameters):
        # The claimant or partner must meet the age and pensionable age cut-off.
        has_pre_cutoff_spa_member = benunit.any(
            benunit.members("is_claimant_or_partner", period)
            & benunit.members("meets_savings_credit_age_requirement", period)
        )
        # Section 3(2) requires a positive amount after the taper.
        amount = savings_credit_amount(benunit, period, parameters)
        return has_pre_cutoff_spa_member & (amount > 0)
