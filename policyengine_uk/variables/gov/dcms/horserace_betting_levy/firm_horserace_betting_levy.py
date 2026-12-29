from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_horserace_betting_levy(Variable):
    value_type = float
    entity = Firm
    label = "Horserace betting levy on the firm"
    documentation = (
        "The horserace betting levy, which bookmakers and betting exchange "
        "providers, remote licensees included, pay to the Horserace Betting "
        "Levy Board (Betting, Gaming and Lotteries Act 1963 s.27): 10% of "
        "the firm's profits on leviable bets so far as they exceed its share "
        "of the £500,000 exempt amount (ss.27(1A) and 27D), floored at 0. "
        "Leviable bets are bets on horse races in Great Britain by people in "
        "Great Britain (s.29A). The year holds the levy period beginning 1 "
        "April, read at 30 April. Not modelled: 2017-18 and earlier (0), "
        "because the first levy period under these rules ran from 26 April "
        "2017 to 31 March 2018 (s.29B), and the Levy Board's earlier annual "
        "levy schemes."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1963/2/section/27",
        "https://www.legislation.gov.uk/ukpga/1963/2/section/27D",
        "https://www.legislation.gov.uk/ukpga/1963/2/section/29A",
        "https://www.legislation.gov.uk/ukpga/1963/2/section/29B",
        "https://www.legislation.gov.uk/uksi/2017/589/made",
    )

    def formula_2018(firm, period, parameters):
        p = parameters(period).gov.dcms.horserace_betting_levy
        profits = firm("firm_british_horserace_betting_profits", period)
        share = clip(firm("firm_horserace_levy_exempt_amount_share", period), 0, 1)
        return p.rate * max_(profits - p.exempt_amount * share, 0)
