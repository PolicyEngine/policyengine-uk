from policyengine_uk.model_api import *


class uc_social_rent_adjudicated_share(Variable):
    value_type = float
    default_value = -1
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Adjudicated annual social rent amount for listed payers"
    documentation = (
        "An amount determined for the listed payers of qualifying ordinary "
        "social rent when the usual allocation is unreasonable. Supply the "
        "determined amount here, including zero where applicable, together "
        "with the underlying rent liability. The default of -1 uses the "
        "calculated allocation."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/35",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/34",
    )
