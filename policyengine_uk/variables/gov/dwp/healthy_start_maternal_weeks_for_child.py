from policyengine_uk.model_api import *
from policyengine_uk.utils.healthy_start import award_shares


class healthy_start_maternal_weeks_for_child(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = "week"
    label = "Healthy Start maternal award weeks associated with the child"

    def formula_2015(person, period, parameters):
        _, maternal = award_shares(person, period, parameters)
        return WEEKS_IN_YEAR * maternal
