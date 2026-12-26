from policyengine_uk.model_api import *


class is_child_or_young_person_for_housing_benefit(Variable):
    value_type = bool
    entity = Person
    label = "Child or young person in the Housing Benefit family"
    documentation = (
        "A child or young person in the family, as for the other legacy "
        "benefits (is_child_or_young_person_for_legacy_benefits), less a care "
        "leaver whom regulation 19(2)(c) leaves out "
        "(is_care_leaver_outside_housing_benefit_family)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/19",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/19",
    )

    def formula(person, period, parameters):
        return person("is_child_or_young_person_for_legacy_benefits", period) & ~person(
            "is_care_leaver_outside_housing_benefit_family", period
        )
