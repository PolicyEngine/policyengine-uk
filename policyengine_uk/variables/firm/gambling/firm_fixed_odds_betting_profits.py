from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fixed_odds_betting_profits(Variable):
    value_type = float
    entity = Firm
    label = "Bookmaker's profits on bets charged at the fixed-odds rate"
    documentation = (
        "The bookmaker's profits on bets charged general betting duty at "
        "the gov.hmrc.gambling_duty.general_betting.rates.fixed_odds rate: "
        "bets in betting shops and on their self-service terminals, remote "
        "bets wholly on horse racing in the UK (Finance Act 2014 ss.127, "
        "127A(5), (7)), and pool bets on horse or dog racing (ss.134, 135). "
        "Leave out on-course bets, which are not charged. Profits are the "
        "stakes due in the year less the winnings paid, plus retained "
        "winnings (ss.131, 132), after losses brought forward. The racing "
        "pools have their own floor at nil (s.135(4)), so add their profits "
        "only when positive. Until 31 March 2027 the Act puts the other "
        "bets here in one class with those in firm_remote_betting_profits "
        "(s.127), so set a loss on either against the other before "
        "supplying them. From 1 April 2027 the classes are separate, so do "
        "not. Only the operator liable for the duty supplies it. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2014/26/section/126",
        "https://www.legislation.gov.uk/ukpga/2014/26/section/127",
        "https://www.legislation.gov.uk/ukpga/2014/26/section/127A",
        "https://www.legislation.gov.uk/ukpga/2014/26/section/135",
    )
