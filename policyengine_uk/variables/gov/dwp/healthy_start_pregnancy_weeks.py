from policyengine_uk.model_api import *


class healthy_start_pregnancy_weeks(Variable):
    label = "Weeks pregnant for Healthy Start"
    documentation = "Weeks of pregnancy at assessment, or zero without a pregnancy input for the year."
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = "week"

    def formula(person, period, parameters):
        return person.empty_array()
