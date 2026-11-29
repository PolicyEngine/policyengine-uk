from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import state_pension_component_split


class basic_state_pension(Variable):
    label = "basic State Pension"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula(person, period, parameters):
        split = state_pension_component_split(person, period, parameters)
        rate = parameters.gov.dwp.state_pension.basic_state_pension.amount(period)
        return split.flat_amount(rate, split.pension_type.possible_values.BASIC)
