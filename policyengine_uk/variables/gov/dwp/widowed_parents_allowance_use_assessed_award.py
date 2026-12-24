from policyengine_uk.model_api import *


class widowed_parents_allowance_use_assessed_award(Variable):
    value_type = bool
    entity = Person
    label = "Work out Widowed Parent's Allowance from entered facts"
    documentation = (
        "Whether to pay widowed_parents_allowance_calculated, worked out from "
        "the widowed_parents_allowance_assessed inputs, instead of the "
        "reported award. Leave it off unless you know all of those facts."
    )
    definition_period = YEAR
    default_value = False
