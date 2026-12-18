from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_diverted_profits(Variable):
    value_type = float
    entity = Firm
    label = "Firm diverted profits"
    documentation = (
        "Profits HMRC charges for the accounting period beginning in the "
        "year. For periods beginning before 1 January 2026, the taxable "
        "diverted profits specified in diverted profits tax charging and "
        "supplementary charging notices (Finance Act 2015 ss.79, 95 and "
        "101), outside ring fence and banking surcharge profits. For periods "
        "beginning on or after 1 January 2026, the unassessed transfer "
        "pricing profits HMRC assesses at the higher corporation tax rate "
        "(Taxation (International and Other Provisions) Act 2010 Part 4A); "
        "the model charges them at the main rate plus 6 points, not at a "
        "higher underlying rate (s.217A(4)). "
        "Supply the amount for the period charged, not the year HMRC issues "
        "the notice or assessment. The model does not apply the s.100 credit "
        "against diverted profits tax for tax already paid on the same "
        "profits: supply profits such that the rate times the input equals "
        "the charge after that credit. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2015/11/section/79/enacted",
        "https://www.legislation.gov.uk/ukpga/2026/11/schedule/5/enacted",
    )
