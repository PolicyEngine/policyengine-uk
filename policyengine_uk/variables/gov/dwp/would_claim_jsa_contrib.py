from policyengine_uk.model_api import *


class would_claim_jsa_contrib(Variable):
    value_type = bool
    entity = Person
    label = "Would claim contribution-based Jobseeker's Allowance"
    documentation = (
        "Whether this person would claim an assessed award if entitled. "
        "This supplied receipt choice applies only in assessed mode."
    )
    definition_period = YEAR
    default_value = False
