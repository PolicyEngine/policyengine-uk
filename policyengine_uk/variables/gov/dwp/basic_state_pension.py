from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import state_pension_components


class basic_state_pension(Variable):
    label = "basic State Pension"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula(person, period, parameters):
        return state_pension_components(person, period, parameters)[0]
