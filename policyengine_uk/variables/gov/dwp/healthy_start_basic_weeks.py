from policyengine_uk.model_api import *
from policyengine_uk.utils.healthy_start import award_shares


class healthy_start_basic_weeks(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = "week"
    label = "Weeks qualifying for the Healthy Start pregnancy or child award"

    def formula_2015(person, period, parameters):
        basic, _ = award_shares(person, period, parameters)
        return WEEKS_IN_YEAR * basic
