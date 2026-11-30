from policyengine_uk.model_api import *


class uc_individual_disabled_child_element(Variable):
    value_type = float
    entity = Person
    label = "Universal Credit disabled child element"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "The lower addition uses positive DLA or PIP awards, including awards "
        "recorded in those fields for equivalent Scottish benefits. The model "
        "also accepts the disability flag as a proxy when award details are "
        "missing. The higher disabled child condition takes precedence."
    )
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/24/2"

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.elements.child.disabled
        child = person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        ) & ~person("is_uc_claimant", period)
        higher_condition = person("meets_uc_higher_disabled_child_condition", period)
        qualifying_award = (person("dla", period) > 0) | (person("pip", period) > 0)
        disabled = qualifying_award | person("is_disabled_for_benefits", period)
        return (child & disabled & ~higher_condition) * p.amount * MONTHS_IN_YEAR
