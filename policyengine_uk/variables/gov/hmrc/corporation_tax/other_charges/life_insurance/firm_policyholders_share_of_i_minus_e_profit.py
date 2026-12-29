from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_policyholders_share_of_i_minus_e_profit(Variable):
    value_type = float
    entity = Firm
    label = "Firm policyholders' share of I minus E profit"
    documentation = (
        "For an insurance company with an I minus E profit, the "
        "policyholders' share of that profit for the accounting period, "
        "determined under Finance Act 2012 section 103. It is charged at "
        "the policyholders' rate instead of the ordinary corporation tax "
        "rates. Leave it out of firm_taxable_trading_profit and "
        "firm_non_trading_profits: it is charged separately here. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2012/14/section/102",
        "https://www.legislation.gov.uk/ukpga/2012/14/section/103",
    )
