from policyengine_uk.model_api import *
from policyengine_uk.utils.disability_overlap import afip, replaced_by_pip


class receives_highest_dla_sc(Variable):
    label = "Receives the highest DLA (self-care) category"
    entity = Person
    definition_period = YEAR
    value_type = bool

    def formula(person, period, parameters):
        category = person("dla_sc_category", period)
        overlap = (afip(person, period) > 0) | replaced_by_pip(person, period)
        paid = person("dla_sc", period) > 0
        return (
            ~person("uses_cdp", period)
            & (~overlap | paid)
            & (category == category.possible_values.HIGHER)
        )
