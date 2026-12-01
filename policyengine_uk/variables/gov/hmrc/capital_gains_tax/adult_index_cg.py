from policyengine_uk.model_api import *
from policyengine_core.simulations import *


class adult_index_cg(Variable):
    value_type = int
    entity = Person
    label = "Household rank by capital gains among people aged 18 or over"
    documentation = (
        "Ranks household members aged 18 or over by gains before the "
        "realisation response, largest first, starting at 1. Within each "
        "household, ties follow the order of the person population. The model "
        "assigns 0 to people under 18 and measures the marginal capital gains "
        "tax rate for the first two ranks."
    )
    definition_period = YEAR

    def formula(person, period, parameters):
        return (
            person.get_rank(
                person.household,
                -person("capital_gains_before_response", period),
                condition=~person("age_under_18", period),
            )
            + 1
        )
