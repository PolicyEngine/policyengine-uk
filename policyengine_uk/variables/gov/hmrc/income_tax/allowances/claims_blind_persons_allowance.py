from policyengine_uk.model_api import *


class claims_blind_persons_allowance(Variable):
    value_type = bool
    entity = Person
    label = "Claims Blind Person's Allowance"
    documentation = (
        "Whether the person claims Blind Person's Allowance. It is false "
        "unless it is entered, because the survey does not record claims. In "
        "England and Wales the person must be registered with the council as "
        "severely sight impaired."
    )
    definition_period = YEAR
    default_value = False
    reference = "https://www.legislation.gov.uk/ukpga/2007/3/section/38"
