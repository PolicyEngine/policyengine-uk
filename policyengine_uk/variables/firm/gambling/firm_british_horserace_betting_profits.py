from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_british_horserace_betting_profits(Variable):
    value_type = float
    entity = Firm
    label = "Profits on leviable bets on British horse racing"
    documentation = (
        "The firm's profits for the horserace betting levy period beginning "
        "1 April of the year (Betting, Gaming and Lotteries Act 1963 "
        "s.27(1B)): its profits as a bookmaker on leviable bets (s.27A) plus "
        "the commission it charges as a betting exchange provider on "
        "leviable bets (s.27C). A leviable bet is a bet on a horse race in "
        "Great Britain made by a person in Great Britain (s.29A). Supply it "
        "before the exempt amount. Only a bookmaker or betting exchange "
        "provider supplies it. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1963/2/section/27",
        "https://www.legislation.gov.uk/ukpga/1963/2/section/27A",
        "https://www.legislation.gov.uk/ukpga/1963/2/section/27C",
        "https://www.legislation.gov.uk/ukpga/1963/2/section/29A",
    )
