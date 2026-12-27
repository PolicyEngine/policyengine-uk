from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_restitution_interest(Variable):
    value_type = float
    entity = Firm
    label = "Firm restitution interest"
    documentation = (
        "Restitution interest arising to the company in the accounting "
        "period: interest HMRC pays on a claim for restitution of tax paid "
        "under a mistake of law or unlawfully demanded, where a final court"
        " determination or a settlement makes it payable and it is not "
        "limited to simple interest at a statutory rate (CTA 2010 section "
        "357YC). In 2015-16 supply only interest finally determined or "
        "settled on or after 21 October 2015, when the charge starts. Give the gross amount, before HMRC's deduction at source. "
        "Leave it out of firm_taxable_trading_profit and "
        "firm_non_trading_profits: it is charged separately here. "
        "Charitable companies are outside the charge: leave 0. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/357YC",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/357YB",
        "https://www.legislation.gov.uk/ukpga/2015/33/section/38",
    )
