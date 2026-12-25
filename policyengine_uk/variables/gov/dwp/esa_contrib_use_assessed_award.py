from policyengine_uk.model_api import *


class esa_contrib_use_assessed_award(Variable):
    value_type = bool
    entity = Person
    label = "Work out contributory Employment and Support Allowance from entered facts"
    documentation = (
        "Whether to pay esa_contrib_calculated, worked out from the "
        "esa_contrib_assessed inputs, instead of the reported award. Leave it "
        "off unless all of those facts are known. It follows the Great "
        "Britain regulations."
    )
    definition_period = YEAR
    default_value = False
