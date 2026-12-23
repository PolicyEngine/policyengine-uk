from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_mobile_spectrum_mhz_2100(Variable):
    value_type = float
    entity = Firm
    label = "National 2100 MHz spectrum held"
    documentation = (
        "Megahertz of national spectrum the firm is licensed to use in the "
        "2100 MHz band (1920.0 to 1979.7 MHz and 2110.3 to 2169.7 MHz), counting both halves of a paired "
        "allocation (for example 2 x 5 MHz is 10). Defaults to 0."
    )
    definition_period = YEAR
    unit = "MHz"
    default_value = 0
    hidden_input = True
    reference = "https://www.legislation.gov.uk/uksi/2025/1053/regulation/3/made"
