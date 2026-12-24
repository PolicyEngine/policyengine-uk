from policyengine_uk.model_api import *


class maternity_allowance_use_assessed_award(Variable):
    value_type = bool
    entity = Person
    label = "Work out Maternity Allowance from entered facts"
    documentation = (
        "Whether to pay maternity_allowance_calculated, worked out from the "
        "maternity_allowance_assessed inputs, instead of the reported award. "
        "Leave it off unless you know all of those facts."
    )
    definition_period = YEAR
    default_value = False
