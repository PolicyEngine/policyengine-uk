from policyengine_uk.model_api import *


class meets_qualifying_young_person_education_or_training_condition_for_pension_credit(
    Variable
):
    value_type = bool
    entity = Person
    label = (
        "Meets qualifying young person education or training condition for "
        "Pension Credit"
    )
    documentation = (
        "The formula accepts either the non-advanced education flag or the "
        "approved training flag. The default education flag uses non-tertiary "
        "education outside apprenticeships as a proxy for the conditions in "
        "regulation 4A, which include provider approval and more than 12 hours "
        "per week on average during term time."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2002/1792/regulation/4A"

    def formula(person, period, parameters):
        return person("is_in_non_advanced_education", period) | person(
            "is_in_approved_training", period
        )
