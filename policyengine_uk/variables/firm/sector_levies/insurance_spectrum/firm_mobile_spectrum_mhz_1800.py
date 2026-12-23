from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_mobile_spectrum_mhz_1800(Variable):
    value_type = float
    entity = Firm
    label = "National 1800 MHz spectrum held"
    documentation = (
        "Megahertz of national spectrum the firm is licensed to use in the "
        "1800 MHz band (1710.1 to 1781.7 MHz and 1805.1 to 1876.7 MHz), counting both halves of a paired "
        "allocation (for example 2 x 5 MHz is 10). Defaults to 0."
    )
    definition_period = YEAR
    unit = "MHz"
    default_value = 0
    hidden_input = True
    reference = "https://www.legislation.gov.uk/uksi/2025/967/regulation/4/made"
