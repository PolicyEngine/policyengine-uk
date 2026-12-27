from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_nhs_sales_older_medicines(Variable):
    value_type = float
    entity = Firm
    label = "Net NHS sales of older branded medicines"
    documentation = (
        "Net sales income (excluding VAT, after discounts and rebates) from the "
        "first relevant supply of older branded medicines (branded medicines "
        "that are not newer medicines, except parallel imports) for health "
        "service use in the year, after each scheme's exemptions (statutory "
        "scheme: SI 2018/345 reg 3(4)). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
