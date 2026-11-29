from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import state_pension_component_split


class new_state_pension(Variable):
    label = "new State Pension"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula(person, period, parameters):
        split = state_pension_component_split(person, period, parameters)
        rate = parameters.gov.dwp.state_pension.new_state_pension.amount(period)
        return split.flat_amount(rate, split.pension_type.possible_values.NEW)
