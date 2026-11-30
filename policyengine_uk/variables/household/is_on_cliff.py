from policyengine_uk.model_api import *


class is_on_cliff(Variable):
    value_type = bool
    entity = Person
    label = "is on a tax-benefit cliff"
    documentation = (
        "Whether the simulated pay rise reduces household net income by at "
        "least half a penny."
    )
    definition_period = YEAR

    def formula(person, period, parameters):
        return person("cliff_gap", period) > 0
