from policyengine_uk.model_api import *
from policyengine_uk.utils.disability_overlap import (
    paid_after_overlap,
    replaced_by_pip,
)


class receives_highest_dla_sc(Variable):
    label = "Receives the highest DLA (self-care) category"
    entity = Person
    definition_period = YEAR
    value_type = bool

    def formula(person, period, parameters):
        category = person("dla_sc_category", period)
        replaced = replaced_by_pip(person, period)
        return (
            ~person("uses_cdp", period)
            & paid_after_overlap(person, period, "dla_sc", replaced)
            & (category == category.possible_values.HIGHER)
        )
