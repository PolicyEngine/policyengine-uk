from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_wales_organic_hectares_dairy_grassland(Variable):
    value_type = float
    entity = Firm
    label = "Certified organic dairy grassland in Wales"
    documentation = (
        "Hectares of the firm's dairy grassland in Wales maintained under organic "
        "certification and claimed for the Welsh organic maintenance "
        "payment in the scheme year. Take the eligible area: dairy grassland is limited to organic dairy livestock units divided by 1.3 per hectare, which the rule does not apply. Read by "
        "firm_wales_organic_maintenance_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "hectare"
    reference = (
        "https://www.gov.wales/maintaining-land-under-organic-certification-2026-html"
    )
