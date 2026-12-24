from policyengine_uk.model_api import *
from policyengine_uk.utils.category_d_state_pension import assessed_category_d_mode
from policyengine_uk.utils.state_pension import NEW, state_pension_component


class new_state_pension(Variable):
    label = "new State Pension"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula(person, period, parameters):
        assessed = assessed_category_d_mode(person, period)
        assessed_amount = 0
        if np.all(assessed):
            return assessed_amount

        reported_amount = state_pension_component(
            person, period, parameters, NEW, applies=~assessed
        )
        return where(assessed, assessed_amount, reported_amount)
