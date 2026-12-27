from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_zev_car_allowance_shortfall(Variable):
    value_type = float
    entity = Firm
    label = "ZEV mandate car allowance shortfall"
    documentation = (
        "Units of the manufacturer's car registration trading scheme (CRTS) "
        "activity for the scheme year (calendar year), plus car club credits "
        "and borrowing charges it must account for, that it does not cover by "
        "surrendering CRTS allowances or credits by 31 December of the "
        "following year (SI 2023/1394 art 28(2)). One unit is one non-zero- "
        "emission car registered. Supply the figure after allocation, banking, "
        "borrowing, trading and conversions; none of these is modelled. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
