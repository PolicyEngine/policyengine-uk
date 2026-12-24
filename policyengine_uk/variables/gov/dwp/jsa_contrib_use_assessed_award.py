from policyengine_uk.model_api import *


class jsa_contrib_use_assessed_award(Variable):
    value_type = bool
    entity = Person
    label = "Use an assessed contribution-based Jobseeker's Allowance award"
    documentation = (
        "Whether to use complete assessed facts for the supported ordinary "
        "Great Britain financial award instead of the reported award. Selecting "
        "this mode affirms that default monetary zeros are assessed zeros; "
        "leave it off when the assessment facts are incomplete or unknown."
    )
    definition_period = YEAR
    default_value = False
