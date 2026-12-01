from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class esa_in_receipt_of_main_phase(Variable):
    value_type = bool
    entity = Person
    label = "Receives main-phase Employment and Support Allowance"
    definition_period = YEAR
    documentation = "A current ESA award with a supplied support component establishes main-phase receipt. Supply receipt directly for other main-phase ESA awards."
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/paragraph/5",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5/paragraph/5",
    )

    def formula_2021(person, period, parameters):
        return current_support_award(person, period)


def current_support_award(person, period):
    support = person("esa_includes_support_component", period)
    if not is_supplied_input(person, "esa_includes_support_component", period, support):
        return person.empty_array()
    receives_esa = (person("esa_contrib", period) > 0) | person(
        "is_on_income_related_esa", period
    )
    return receives_esa & support
