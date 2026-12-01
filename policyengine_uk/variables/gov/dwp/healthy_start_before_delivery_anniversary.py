from policyengine_uk.model_api import *


class healthy_start_before_delivery_anniversary(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "The child's first estimated delivery anniversary has yet to pass"
    documentation = (
        "Set this on a child aged one or over if the first anniversary of the "
        "estimated date of delivery is still ahead at assessment. The legacy "
        "maternal route uses this condition as an alternative to age under one."
    )

    def formula(person, period, parameters):
        return person.filled_array(False)
