from policyengine_uk.model_api import *


class esa_contrib_use_assessed_award(Variable):
    value_type = bool
    entity = Person
    label = "Work out contributory Employment and Support Allowance from entered facts"
    documentation = (
        "Whether to pay esa_contrib_calculated, worked out from the "
        "esa_contrib_assessed inputs, instead of the reported award. Leave it "
        "off unless all of those facts are known. It follows the Great "
        "Britain regulations. For about half a year in the support group, in a "
        "family that the benefit cap would otherwise reduce, net income can be "
        "further from the law than with the switch off, by up to about £5,400 "
        "too much a year."
    )
    definition_period = YEAR
    default_value = False
