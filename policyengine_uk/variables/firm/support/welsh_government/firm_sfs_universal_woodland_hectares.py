from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_sfs_universal_woodland_hectares(Variable):
    value_type = float
    entity = Firm
    label = "Woodland hectares in the Sustainable Farming Scheme Universal layer"
    documentation = (
        "Hectares of farm woodland the firm manages under UA9 of the Welsh "
        "Sustainable Farming Scheme Universal layer in the scheme year, "
        "excluding common land. Read by firm_welsh_sfs_universal_receipt. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "ha"
    reference = (
        "https://www.gov.wales/sustainable-farming-scheme-2026-scheme-description-html"
    )
