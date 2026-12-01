from policyengine_uk.model_api import *
from policyengine_uk.utils.pension_credit import (
    reached_spa_before_savings_credit_cutoff,
)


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
        meets_age_requirement = benunit.any(
            benunit.members("is_claimant_or_partner", period)
            & benunit.members("meets_savings_credit_age_requirement", period)
        )
        income = benunit("savings_credit_income", period)
        sc = parameters(period).gov.dwp.pension_credit.savings_credit
        relation_type = benunit("relation_type", period)
        threshold = sc.threshold[relation_type] * WEEKS_IN_YEAR
        meets_income_threshold = income > threshold
        return meets_age_requirement & meets_income_threshold

    def formula_2016(benunit, period, parameters):
        eligible = is_savings_credit_eligible.formula(benunit, period, parameters)
        person = benunit.members
        claimant_or_partner = person("is_claimant_or_partner", period)
        reached_before_cutoff = reached_spa_before_savings_credit_cutoff(
            person, period, parameters
        )
        # Section 3ZA uses pensionable age at the 2016 cutoff for both members.
        mixed_cutoff_couple = benunit.any(
            claimant_or_partner & reached_before_cutoff
        ) & benunit.any(claimant_or_partner & ~reached_before_cutoff)
        has_continuous_entitlement = benunit.any(
            claimant_or_partner
            & person("has_continuous_savings_credit_entitlement", period)
        )
        return eligible & (~mixed_cutoff_couple | has_continuous_entitlement)
