from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_fwn_transition_riparian_strip_7m_metres(Variable):
    value_type = float
    entity = Firm
    label = "Metres of new 7 metre riparian buffer strip (Farming with Nature Transition Scheme)"
    documentation = (
        "Metres of new 7 metre riparian buffer strip that the firm completed "
        "in the scheme year (the model year) and that is eligible for payment "
        "under Northern Ireland's Farming with Nature Transition Scheme. Year "
        "2 work must be complete by 28 February 2027. Read by "
        "firm_ni_farming_with_nature_transition_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "metre"
    reference = [
        "https://www.legislation.gov.uk/nisr/2025/101/made",
        "https://www.legislation.gov.uk/nisr/2026/105/made",
    ]
