from policyengine_uk.model_api import *


class jsa_contrib_assessed_conditions_met(Variable):
    value_type = bool
    entity = Person
    label = "Assessed contribution-based Jobseeker's Allowance conditions met"
    documentation = (
        "Whether an external assessment confirms the National Insurance and "
        "non-financial conditions for the supported ordinary Great Britain "
        "claim. Financial deductions are calculated separately."
    )
    definition_period = YEAR
    default_value = False
