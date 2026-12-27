from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_wales_organic_hectares_rotational_crops_and_temporary_grass(Variable):
    value_type = float
    entity = Firm
    label = "Certified organic rotational crops and temporary grass in Wales"
    documentation = (
        "Hectares of the firm's rotational crops and temporary grass in Wales maintained under organic "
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
