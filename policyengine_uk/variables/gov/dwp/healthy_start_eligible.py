from policyengine_uk.model_api import *


class healthy_start_eligible(Variable):
    label = "Eligible for Healthy Start"
    entity = Person
    definition_period = YEAR
    value_type = bool

    def formula(person, period, parameters):
        return person("healthy_start_qualifying_weeks", period) > 0
