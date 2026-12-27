from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_sfs_universal_eligible_hectares(Variable):
    value_type = float
    entity = Firm
    label = "Eligible hectares in the Sustainable Farming Scheme Universal layer"
    documentation = (
        "Eligible hectares the firm enters in the Welsh Sustainable Farming "
        "Scheme Universal layer in the scheme (calendar) year, including its "
        "apportioned share of common land. Read by "
        "firm_welsh_sfs_universal_receipt for the whole farm, social value "
        "and stability payments. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "ha"
    reference = (
        "https://www.gov.wales/sustainable-farming-scheme-2026-scheme-description-html"
    )
