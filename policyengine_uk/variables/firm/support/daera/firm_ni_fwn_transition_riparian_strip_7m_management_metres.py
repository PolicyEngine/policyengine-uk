from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_fwn_transition_riparian_strip_7m_management_metres(Variable):
    value_type = float
    entity = Firm
    label = "Metres of 7 metre riparian buffer strip managed (Farming with Nature Transition Scheme)"
    documentation = (
        "Metres of 7 metre riparian buffer strip managed that the firm "
        "completed in the scheme year (the model year) and that is eligible "
        "for payment under Northern Ireland's Farming with Nature Transition "
        "Scheme. The scheme pays for it only in 2026-27. Year 2 work must be "
        "complete by 28 February 2027. Read by "
        "firm_ni_farming_with_nature_transition_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "metre"
    reference = "https://www.legislation.gov.uk/nisr/2026/105/made"
