from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class housing_benefit_esa_support_qualifies(Variable):
    value_type = bool
    entity = Person
    label = "Qualifies for the Housing Benefit ESA support component"
    definition_period = YEAR
    documentation = (
        "The model uses a current ESA award with a supplied support component "
        "status. Supply the Housing Benefit qualification directly for a "
        "credits-only case."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/2025-04-07",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/2025-04-07",
    )

    def formula_2021(person, period, parameters):
        award_status = "esa_includes_support_component"
        support = person(award_status, period)
        if not is_supplied_input(person, award_status, period, support):
            return person.empty_array()
        receives_esa = (person("esa_contrib", period) > 0) | person(
            "is_on_income_related_esa", period
        )
        return receives_esa & support
