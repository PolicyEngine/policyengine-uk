from policyengine_uk.model_api import *
from policyengine_uk.variables.misc.categories.lower_or_higher import LowerOrHigher


class cdp_mobility_category(Variable):
    label = "Child Disability Payment mobility award category"
    documentation = (
        "When supplied, this award category takes precedence over the legacy "
        "disability benefit inputs for this component, including a category of None."
    )
    entity = Person
    definition_period = YEAR
    value_type = Enum
    possible_values = LowerOrHigher
    default_value = LowerOrHigher.NONE
