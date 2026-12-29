from policyengine_uk.model_api import *


class esa_contrib_assessed_conditions_met(Variable):
    value_type = bool
    entity = Person
    label = "Contributory Employment and Support Allowance conditions met"
    documentation = (
        "Whether the person meets the conditions for a contributory (new "
        "style) award: the National Insurance contributions, limited "
        "capability for work, being under State Pension age and a claim. The "
        "model does not test them. A pension that reduces the award to nil "
        "does not change entitlement. A missing or false answer keeps the report."
    )
    definition_period = YEAR
    default_value = False
    reference = "https://www.legislation.gov.uk/ukpga/2007/5/section/1"
