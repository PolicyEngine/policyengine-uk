from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_wales_organic_hectares_upland_and_specified_land(Variable):
    value_type = float
    entity = Firm
    label = "Certified organic upland and specified land in Wales"
    documentation = (
        "Hectares of the firm's upland and specified land in Wales maintained under organic "
        "certification and claimed for the Welsh organic maintenance "
        "payment in the scheme year. Read by "
        "firm_wales_organic_maintenance_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "hectare"
    reference = (
        "https://www.gov.wales/maintaining-land-under-organic-certification-2026-html"
    )
