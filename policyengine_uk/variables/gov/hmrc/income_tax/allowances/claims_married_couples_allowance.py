from policyengine_uk.model_api import *


class claims_married_couples_allowance(Variable):
    value_type = bool
    entity = BenUnit
    label = "Claims Married Couple's Allowance"
    documentation = (
        "Whether the couple claims Married Couple's Allowance. It is false "
        "unless it is entered, because the survey does not record claims. One "
        "spouse or civil partner must have been born before 6 April 1935. A "
        "couple that claims it cannot also use Marriage Allowance."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/3/section/45",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/46",
    )
