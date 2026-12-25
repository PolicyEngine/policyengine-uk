from policyengine_uk.model_api import *
from policyengine_uk.utils.disability_overlap import afip, replaced_by_pip


class dla_sc_middle_plus(Variable):
    value_type = bool
    entity = Person
    label = "Receives at least middle-rate DLA (self-care)"
    definition_period = YEAR

    def formula(person, period, parameters):
        category = person("dla_sc_category", period)
        categories = category.possible_values
        overlap = (afip(person, period) > 0) | replaced_by_pip(person, period)
        paid = person("dla_sc", period) > 0
        return (
            ~person("uses_cdp", period)
            & (~overlap | paid)
            & is_in(
                category,
                [categories.MIDDLE, categories.HIGHER],
            )
        )
