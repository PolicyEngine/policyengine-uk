from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.pension_credit.savings_credit.savings_credit import (
    savings_credit_amount,
)


class is_savings_credit_eligible(Variable):
    label = "Meets the Savings Credit age and income conditions"
    documentation = (
        "A claimant or partner meets the Savings Credit age requirement and "
        "the tapered amount is positive after weekly rounding. Separate "
        "Pension Credit checks apply to the award. Regulation 7A applies when "
        "one partner attained pensionable age before 6 April 2016 and the other "
        "attained it later or has yet to attain it. It requires a pre-cut-off "
        "Savings Credit award and continuous entitlement from the cut-off. "
        "The model does not check that award history."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = bool
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/3",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/3ZA",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/7",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/7A",
    )

    def formula(benunit, period, parameters):
        # The claimant or partner must meet the age and pensionable age cut-off.
        has_pre_cutoff_spa_member = benunit.any(
            benunit.members("is_claimant_or_partner", period)
            & benunit.members("meets_savings_credit_age_requirement", period)
        )
        # Section 3(2) requires a positive amount after the taper.
        amount = savings_credit_amount(benunit, period, parameters)
        return has_pre_cutoff_spa_member & (amount > 0)
