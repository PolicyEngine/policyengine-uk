from policyengine_uk.model_api import *


class car_is_ved_exempt(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Car has a vehicle excise duty exemption"
    documentation = (
        "Defaults to false. Enter true for a qualifying disabled person's car "
        "or a historic car built before the cutoff but registered on or after "
        "it. Earlier registration establishes historic status automatically."
    )
