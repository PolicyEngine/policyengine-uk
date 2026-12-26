from policyengine_uk.model_api import *


class is_shared_ownership_tenancy(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    label = "Shared ownership tenancy or Northern Ireland equity-sharing lease"
    documentation = "Supply for the rented share recorded as social rent."
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/A13",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/36",
    )
