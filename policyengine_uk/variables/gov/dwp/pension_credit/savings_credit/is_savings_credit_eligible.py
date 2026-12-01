from policyengine_uk.model_api import *


class is_savings_credit_eligible(Variable):
    label = "Eligible for Savings Credit"
    entity = BenUnit
    definition_period = YEAR
    value_type = bool
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/3",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/3ZA",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/7A",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        claimant_or_partner = person("is_claimant_or_partner", period)
        meets_age_requirement = benunit.any(
            claimant_or_partner & person("meets_savings_credit_age_requirement", period)
        )
        before_cutoff = person(
            "reached_state_pension_age_before_savings_credit_cutoff", period
        )
        mixed_cohorts = benunit.any(claimant_or_partner & before_cutoff) & benunit.any(
            claimant_or_partner & ~before_cutoff
        )
        continuous_entitlement = benunit.any(
            claimant_or_partner
            & person("has_continuous_savings_credit_entitlement", period)
        )
        cutoff_year = parameters(
            period
        ).gov.dwp.pension_credit.savings_credit.cutoff_year
        requires_continuity = (period.start.year >= cutoff_year) & mixed_cohorts
        positive_award = benunit("savings_credit_amount", period) > 0
        return (
            meets_age_requirement
            & (~requires_continuity | continuous_entitlement)
            & positive_award
        )
