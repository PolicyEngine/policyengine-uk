from policyengine_uk.model_api import *


class uc_listed_young_rent_payer(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Household rent payer listed as a child or qualifying young person"
    defined_for = "uc_potential_listed_young_rent_payer"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/2",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/2",
    )

    def formula(person, period, parameters):
        return person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        )
