from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_other_spread_betting_profits(Variable):
    value_type = float
    entity = Firm
    label = "Bookmaker's profits on non-financial spread bets"
    documentation = (
        "The profits of a bookmaker in the UK on spread bets on any other "
        "matter, such as sport, charged general betting duty at the "
        "gov.hmrc.gambling_duty.general_betting.rates.other_spread rate "
        "(Finance Act 2014 ss.128, 130). Profits are the stakes due in the "
        "year less the winnings paid, plus retained winnings (ss.131, 132), "
        "after losses brought forward. Only the operator liable for the "
        "duty supplies it. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2014/26/section/128",
        "https://www.legislation.gov.uk/ukpga/2014/26/section/130",
    )
