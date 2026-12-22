from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_zev_van_allowance_shortfall(Variable):
    value_type = float
    entity = Firm
    label = "ZEV mandate van allowance shortfall"
    documentation = (
        "Units of the manufacturer's van registration trading scheme (VRTS) "
        "activity for the scheme year (calendar year), plus car club credits "
        "and borrowing charges it must account for, that it does not cover by "
        "surrendering VRTS allowances or credits by 31 December of the "
        "following year (SI 2023/1394 art 60(2)). One unit is one non-zero- "
        "emission van registered. Supply the figure after allocation, banking, "
        "borrowing, trading and conversions; none of these is modelled. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
