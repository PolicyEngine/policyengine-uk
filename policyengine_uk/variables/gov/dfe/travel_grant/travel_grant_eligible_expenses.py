from policyengine_uk.model_api import *


class travel_grant_eligible_expenses(Variable):
    value_type = float
    entity = Person
    label = "Eligible expenses for Travel Grant"
    documentation = (
        "Eligible travel, visa, insurance, and related Travel Grant expenses. "
        "This must be set explicitly in simulations. "
        "It applies only to the year it is entered for. Enter it again for "
        "any later year it is true of."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    set_input = set_input_dispatch_by_period
