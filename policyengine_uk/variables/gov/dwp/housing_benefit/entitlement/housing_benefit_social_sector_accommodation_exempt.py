from policyengine_uk.model_api import *


class housing_benefit_social_sector_accommodation_exempt(Variable):
    value_type = bool
    entity = BenUnit
    label = "Accommodation exempt from the Housing Benefit social sector size criteria"
    documentation = (
        "Whether the claim is for qualifying temporary accommodation, "
        "supported exempt accommodation, a houseboat mooring charge or a "
        "site payment for a caravan or mobile home."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/A13",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/A14",
        "https://www.legislation.gov.uk/uksi/2006/217/schedule/3/paragraph/4",
        "https://www.legislation.gov.uk/nisr/2006/407/schedule/3/paragraph/4",
    )
