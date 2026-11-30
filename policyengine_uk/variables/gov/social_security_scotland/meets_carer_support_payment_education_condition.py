from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.highest_education import (
    EducationType,
)


class meets_carer_support_payment_education_condition(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Carer Support Payment education condition"
    documentation = (
        "Regulation 13 limits entitlement for people under 20 in full-time "
        "non-advanced education or certain training. The model uses the "
        "full-time education flag and education stage to identify courses and "
        "benefit-unit roles to identify couples and responsibility for children. "
        "Supply this condition directly if the course or training has a "
        "different legal classification, for example because of supervised "
        "hours, the type of training or provision by an employer."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/13/2025-04-06",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/13/2026-04-06",
    )

    def formula(person, period, parameters):
        benunit = person.benunit
        is_claimant_or_partner = person("is_claimant_or_partner", period)
        full_time = person("is_in_full_time_education", period)
        stage = person("current_education", period)
        higher_education = person("in_HE", period) | (stage == EducationType.TERTIARY)
        apprentice = person("is_apprentice", period)
        in_education = (
            full_time | higher_education | (stage != EducationType.NOT_IN_EDUCATION)
        )
        excluded_course = full_time & ~higher_education & ~apprentice
        responsible_for_child = is_claimant_or_partner & benunit(
            "is_responsible_for_child_or_qualifying_young_person_for_universal_credit",
            period,
        )
        personal_exception = responsible_for_child | person(
            "carer_support_payment_has_personal_education_exception", period
        )
        in_couple = is_claimant_or_partner & (benunit.sum(is_claimant_or_partner) == 2)
        allows_partner = is_claimant_or_partner & (~in_education | personal_exception)
        partner_exception = in_couple & (benunit.sum(allows_partner) > allows_partner)
        return (
            (person("age", period) >= 20)
            | ~excluded_course
            | personal_exception
            | partner_exception
        )
