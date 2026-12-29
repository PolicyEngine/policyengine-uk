from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory


class adp_mobility_category(Variable):
    label = "Adult Disability Payment mobility award category"
    documentation = (
        "When supplied, this award category takes precedence over the legacy "
        "disability benefit inputs for this component, including a category of None. "
        "The exception is a person with PIP mobility descriptors or activity "
        "points for this or an earlier year, which Adult Disability Payment also "
        "uses. A category given for one person is stored for everyone, with None "
        "for anyone not given one, so for that person None counts as not given, "
        "and their latest evidence decides. To say that such a person has no "
        "award, enter total points of 0 (`pip_m_points`) and no standard or "
        "enhanced category for the same year, which would come first."
    )
    entity = Person
    definition_period = YEAR
    value_type = Enum
    possible_values = PIPCategory
    default_value = PIPCategory.NONE
