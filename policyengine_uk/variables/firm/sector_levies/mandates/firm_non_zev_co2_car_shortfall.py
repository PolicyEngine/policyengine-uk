from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_non_zev_co2_car_shortfall(Variable):
    value_type = float
    entity = Firm
    label = "Non-ZEV car CO2 scheme shortfall (g/km units)"
    documentation = (
        "Units of the manufacturer's non-zero-emission car CO2 trading scheme "
        "(CCTS) activity for the scheme year not covered by surrendered CCTS "
        "allowances (SI 2023/1394 art 39(2)). One unit is one gram of CO2 per "
        "km of one non-zero-emission car registered, after eco-innovation "
        "savings (art 36). Supply the figure after the baseline allocation (Sch "
        "1), trading and conversions, which are not modelled. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
