from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.num_disabled_claimants_or_partners_for_legacy_benefits import (
    meets_legacy_disability_premium_condition,
)


def hb_excludes_disability_premium(benunit, period):
    """HB Schedule 3 paragraphs 12 and 13(9), separate from IS and CTR."""
    person = benunit.members
    recipients = person(
        "is_claimant_or_partner", period
    ) & meets_legacy_disability_premium_condition(person, period)
    pension_age = person("has_attained_state_pension_credit_qualifying_age", period)
    only_older = benunit.any(recipients) & ~benunit.any(recipients & ~pension_age)
    return only_older | benunit(
        "housing_benefit_claimant_has_limited_capability_for_work", period
    )


class housing_benefit_claimant_has_limited_capability_for_work(Variable):
    value_type = bool
    entity = BenUnit
    label = "Housing Benefit claimant has limited capability for work"
    documentation = (
        "Whether the Housing Benefit claimant has, or is treated as having, "
        "limited capability for work, as Employment and Support Allowance "
        "decides it. Such a claimant gets no disability premium. A partner's "
        "limited capability for work does not count. "
        "Enter it where it is known. Otherwise the model takes it from an award "
        "of Employment and Support Allowance: main-phase entitlement entered "
        "for the claimant (housing_benefit_has_main_phase_esa), or an award of "
        "their own (has_own_esa_award). The data do not say which partner "
        "claims, and a couple may choose (regulation 82(1)), so without "
        "main-phase entitlement a couple counts only where both have an award. "
        "Where just one has an award and is in fact the claimant, enter this "
        "input, or the model gives a premium that the law does not. "
        "This input does not give the claimant the 20 pounds a week earnings "
        "disregard for the work-related activity group "
        "(housing_benefit_special_earnings_disregard_eligible). "
        "A claimant with limited capability for "
        "work who has only National Insurance credits needs this input, because "
        "the same credits also cover weeks of statutory sick pay."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/13",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/paragraph/13",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/82",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        claimant_or_partner = person("is_claimant_or_partner", period)
        has_award = claimant_or_partner & person("has_own_esa_award", period)
        everyone_has_award = benunit.any(has_award) & (
            benunit.sum(has_award) == benunit.sum(claimant_or_partner)
        )
        return benunit("housing_benefit_has_main_phase_esa", period) | (
            everyone_has_award
        )
