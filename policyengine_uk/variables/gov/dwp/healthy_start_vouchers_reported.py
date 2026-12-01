from policyengine_uk.model_api import *
from policyengine_uk.utils.healthy_start_reports import (
    OMITTED,
    HealthyStartVoucherVariable,
)


class healthy_start_vouchers_reported(HealthyStartVoucherVariable):
    label = "Reported Healthy Start food award"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    hidden_input = True

    def formula(person, period, parameters):
        return person.filled_array(OMITTED)
