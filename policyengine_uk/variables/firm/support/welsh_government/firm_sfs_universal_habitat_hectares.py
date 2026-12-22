from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_sfs_universal_habitat_hectares(Variable):
    value_type = float
    entity = Firm
    label = "Habitat hectares in the Sustainable Farming Scheme Universal layer"
    documentation = (
        "Hectares of habitat the firm maintains (UA5) or temporary habitat it "
        "creates (UA6) to meet the 10% habitat rule of the Welsh Sustainable "
        "Farming Scheme Universal layer in the scheme year, excluding common "
        "land. Read by firm_welsh_sfs_universal_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "ha"
    reference = (
        "https://www.gov.wales/sustainable-farming-scheme-2026-scheme-description-html"
    )
