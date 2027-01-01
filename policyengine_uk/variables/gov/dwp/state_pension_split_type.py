from policyengine_uk.model_api import *


class StatePensionSplitType(Enum):
    BASIC = "basic"
    NEW = "new"
    NONE = "none"
    NOT_SUPPLIED = "not supplied"


class state_pension_split_type(Variable):
    label = "State Pension type used to fit the split"
    documentation = (
        "Supply BASIC, NEW or NONE for the person's report year (the "
        "dataset's first year for survey data) alongside "
        "state_pension_flat_share and state_pension_addon_weekly_base. "
        "NOT_SUPPLIED means the person has no fitted type and uses the default split."
    )
    entity = Person
    definition_period = YEAR
    value_type = Enum
    possible_values = StatePensionSplitType
    default_value = StatePensionSplitType.NOT_SUPPLIED
