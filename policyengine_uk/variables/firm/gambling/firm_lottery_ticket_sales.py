from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_lottery_ticket_sales(Variable):
    value_type = float
    entity = Firm
    label = "Price of the chargeable lottery tickets sold"
    documentation = (
        "What is paid in the year for tickets or chances in a lottery the "
        "firm promotes, or the price shown on the ticket where that is "
        "higher, on which lottery duty is charged (Finance Act 1993 s.25). "
        "Leave out bingo, exempt lotteries and lotteries run under a "
        "Gambling Act 2005 operating licence, which are not charged "
        "(s.24(3), (4)). Only the promoter supplies it (s.27). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1993/34/section/24",
        "https://www.legislation.gov.uk/ukpga/1993/34/section/25",
        "https://www.legislation.gov.uk/ukpga/1993/34/section/27",
    )
