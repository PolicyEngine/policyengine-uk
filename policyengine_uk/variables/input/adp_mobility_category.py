from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory


class adp_mobility_category(Variable):
    label = "Adult Disability Payment mobility award category"
    documentation = (
        "When supplied, this award category takes precedence over the legacy "
        "disability benefit inputs for this component, including a category of None. "
        "Total points (`pip_m_points`) for a later year replace it. From age 65 or "
        "State Pension age, whichever is later, such points don't replace None. "
        "The other exception is a person with PIP mobility descriptors or activity "
        "points for this or an earlier year, which Adult Disability Payment also "
        "uses. For that person None counts as not given and their latest "
        "evidence decides. Someone else's category never overrides the "
        "person's own points or earlier award. To say that a person with activities has no "
        "award, enter total points of 0 (`pip_m_points`) and no standard or "
        "enhanced category for the same year, which would come first."
    )
    entity = Person
    definition_period = YEAR
    value_type = Enum
    possible_values = PIPCategory
    default_value = PIPCategory.NONE
