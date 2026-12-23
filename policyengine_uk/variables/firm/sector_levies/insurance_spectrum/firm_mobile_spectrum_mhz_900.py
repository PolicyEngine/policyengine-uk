from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_mobile_spectrum_mhz_900(Variable):
    value_type = float
    entity = Firm
    label = "National 900 MHz spectrum held"
    documentation = (
        "Megahertz of national spectrum the firm is licensed to use in the "
        "900 MHz band (880.1 to 914.9 MHz and 925.1 to 959.9 MHz), counting both halves of a paired "
        "allocation (for example 2 x 5 MHz is 10). Defaults to 0."
    )
    definition_period = YEAR
    unit = "MHz"
    default_value = 0
    hidden_input = True
    reference = "https://www.legislation.gov.uk/uksi/2025/967/regulation/3/made"
