from policyengine_uk.model_api import *


class uc_social_sector_bereavement_protection_share(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit bereavement protection share"
    documentation = "The share of the fiscal year for which the assessment period of the death and the following two assessment periods preserve the earlier bedroom entitlement."
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/37",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/39",
    )
