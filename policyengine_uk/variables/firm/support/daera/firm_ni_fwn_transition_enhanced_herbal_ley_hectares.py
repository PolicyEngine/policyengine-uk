from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_fwn_transition_enhanced_herbal_ley_hectares(Variable):
    value_type = float
    entity = Firm
    label = "Hectares of enhanced herbal ley (Farming with Nature Transition Scheme)"
    documentation = (
        "Hectares of enhanced herbal ley that the firm completed in the "
        "scheme year (the model year) and that is eligible for payment under "
        "Northern Ireland's Farming with Nature Transition Scheme. The scheme "
        "pays for it only in 2026-27. Year 2 work must be complete by 28 "
        "February 2027. Read by "
        "firm_ni_farming_with_nature_transition_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "ha"
    reference = "https://www.legislation.gov.uk/nisr/2026/105/made"
