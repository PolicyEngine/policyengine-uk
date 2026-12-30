from policyengine_uk.model_api import *


class is_placed_child_or_young_person_for_housing_benefit(Variable):
    value_type = bool
    entity = Person
    label = "Placed child or young person for Housing Benefit"
    documentation = (
        "A child or young person placed with the claimant or partner for "
        "fostering or adoption, as for the other legacy benefits "
        "(is_child_or_young_person_placed_with_family), less a 16- or "
        "17-year-old whom regulation 19(2)(c) leaves out of young person "
        "(is_care_leaver_outside_housing_benefit_family). Regulation 21(3) "
        "(Northern Ireland regulation 19(3)) applies only to a child or "
        "young person, so such a person occupies the dwelling."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/19",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/21",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/19",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/21",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/17",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/19",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/17",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/19",
    )

    def formula(person, period, parameters):
        return person("is_child_or_young_person_placed_with_family", period) & ~person(
            "is_care_leaver_outside_housing_benefit_family", period
        )
