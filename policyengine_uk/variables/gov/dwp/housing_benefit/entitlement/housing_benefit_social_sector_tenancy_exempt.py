from policyengine_uk.model_api import *


class housing_benefit_social_sector_tenancy_exempt(Variable):
    value_type = bool
    entity = BenUnit
    label = "Tenancy exempt from the Housing Benefit social sector size criteria"
    documentation = "Whether the authority assesses rent under another statutory route, including an excluded tenancy or a continuing old-scheme tenancy protection."
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/A13",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/A14",
    )
