from policyengine_uk.model_api import *


class housing_benefit_regulation_9_exclusion(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = False
    label = "Treated as not liable under Housing Benefit regulation 9(1)"
    documentation = (
        "Set for a payer whose rent to the household head is excluded under "
        "regulation 9(1), for example rent to a former partner for the home "
        "they occupied together before separating. This keeps the payer in "
        "the Housing Benefit severe disability premium resident test."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/9",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/9",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/9",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/9",
    )
