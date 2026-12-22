from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_nhs_sales_newer_medicines(Variable):
    value_type = float
    entity = Firm
    label = "Net NHS sales of newer branded medicines"
    documentation = (
        "Net sales income (excluding VAT, after discounts and rebates) from the "
        "first relevant supply of newer branded medicines for health service "
        "use in the year: VPAG newer medicines, or statutory scheme newer "
        "presentations (SI 2018/345 reg 3B). Exclude new active substance sales "
        "(firm_nhs_sales_new_active_substances), parallel imports and the other "
        "sales each scheme exempts (statutory scheme reg 3(4): low cost "
        "presentations, central stockpile and vaccine supplies, pre-2018 "
        "contracts). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
