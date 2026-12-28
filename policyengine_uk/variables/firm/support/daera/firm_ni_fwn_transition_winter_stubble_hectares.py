from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_fwn_transition_winter_stubble_hectares(Variable):
    value_type = float
    entity = Firm
    label = (
        "Hectares of winter stubble retained (Farming with Nature Transition Scheme)"
    )
    documentation = (
        "Hectares of winter stubble retained that the firm completed in the "
        "scheme year (the model year) and that is eligible for payment under "
        "Northern Ireland's Farming with Nature Transition Scheme. Year 2 "
        "work must be complete by 28 February 2027. Read by "
        "firm_ni_farming_with_nature_transition_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "ha"
    reference = [
        "https://www.legislation.gov.uk/nisr/2025/101/made",
        "https://www.legislation.gov.uk/nisr/2026/105/made",
    ]
