from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import NEW, state_pension_component


class new_state_pension(Variable):
    label = "new State Pension"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula(person, period, parameters):
        return state_pension_component(person, period, parameters, NEW)
