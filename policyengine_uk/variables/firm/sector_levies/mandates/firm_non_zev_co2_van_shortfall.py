from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_non_zev_co2_van_shortfall(Variable):
    value_type = float
    entity = Firm
    label = "Non-ZEV van CO2 scheme shortfall (g/km units)"
    documentation = (
        "Units of the manufacturer's non-zero-emission van CO2 trading scheme "
        "(VCTS) activity for the scheme year not covered by surrendered VCTS "
        "allowances (SI 2023/1394 art 71(2)). One unit is one gram of CO2 per "
        "km of one non-zero-emission van registered (art 68). Supply the figure "
        "after the baseline allocation, trading and conversions, which are not "
        "modelled. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
