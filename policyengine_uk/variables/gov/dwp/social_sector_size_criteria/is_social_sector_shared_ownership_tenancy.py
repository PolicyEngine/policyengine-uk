from policyengine_uk.model_api import *


class is_social_sector_shared_ownership_tenancy(Variable):
    value_type = bool
    entity = BenUnit
    label = "Social sector shared ownership tenancy"
    documentation = "Whether the renter has a qualifying shared ownership tenancy or Northern Ireland equity-sharing lease."
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/36",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/35",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/A13",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/A14",
    )
