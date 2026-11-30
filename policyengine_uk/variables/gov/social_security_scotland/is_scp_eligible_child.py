from policyengine_uk.model_api import *
from policyengine_uk.utils.scottish_child_payment import (
    scottish_child_payment_weekly_rate,
)


class is_scp_eligible_child(Variable):
    label = "Eligible for Scottish Child Payment"
    documentation = "Whether the child meets the Scottish Child Payment age limit while the payment is available in the fiscal year."
    entity = Person
    definition_period = YEAR
    value_type = bool

    def formula(person, period, parameters):
        return scottish_child_payment_weekly_rate(person, period, parameters) > 0
