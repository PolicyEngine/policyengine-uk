from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_uk_property_business_profit(Variable):
    value_type = float
    entity = Firm
    label = "Firm UK property business profit"
    documentation = (
        "The part of firm_non_trading_profits that is the result of the "
        "company's UK property business, after its ordinary expenses and any "
        "land remediation spend, and before the 50% additional deduction for "
        "that spend. Negative for a loss. It is never added to profits again: "
        "it only separates a UK property business loss, which can support a "
        "land remediation tax credit (CTA 2009 s.1152) and cannot be carried "
        "back (CTA 2010 s.62), from other non-trading profits and deficits. "
        "Supply it where firm_non_trading_profits nets a property profit "
        "against another deficit, or a property loss against other profits: "
        "left at 0, the property result is read as nil and all of "
        "firm_non_trading_profits as coming from other sources. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/62",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1152",
    )
