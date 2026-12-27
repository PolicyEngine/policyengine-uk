from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_remote_betting_profits(Variable):
    value_type = float
    entity = Firm
    label = "Bookmaker's profits on other remote bets"
    documentation = (
        "The bookmaker's profits on bets made by internet, telephone, "
        "television, radio or other remote communication by UK persons, "
        "charged general betting duty at the "
        "gov.hmrc.gambling_duty.general_betting.rates.remote rate (Finance "
        "Act 2014 s.127A, for bets from 1 April 2027; s.127 before). Leave "
        "out spread and pool bets, self-service terminals in betting shops, "
        "and bets wholly on horse racing in the UK, which go in the other "
        "betting inputs, and on-course bets, which are not charged. Profits "
        "are the stakes due in the year less the winnings paid, plus "
        "retained winnings (ss.131, 132), after losses brought forward. "
        "Until 31 March 2027 the Act puts these bets in one class with shop "
        "bets (s.127), so set a loss on either against the other before "
        "supplying them. From 1 April 2027 the classes are separate, so do "
        "not; a loss from before that date can then be brought forward only "
        "against the bets in firm_fixed_odds_betting_profits other than "
        "racing pools, not against these (ss.127(4), 127A(4)). Only the "
        "operator liable for the duty supplies it. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2014/26/section/127",
        "https://www.legislation.gov.uk/ukpga/2014/26/section/127A",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/87",
    )
