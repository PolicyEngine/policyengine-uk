from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory


class adp_daily_living_category(Variable):
    label = "Adult Disability Payment daily living award category"
    documentation = (
        "When supplied, this award category takes precedence over the legacy "
        "disability benefit inputs for this component, including a category of None."
    )
    entity = Person
    definition_period = YEAR
    value_type = Enum
    possible_values = PIPCategory
    default_value = PIPCategory.NONE
