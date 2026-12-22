from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_pool_betting_profits(Variable):
    value_type = float
    entity = Firm
    label = "Bookmaker's profits on non-racing pool bets"
    documentation = (
        "The bookmaker's profits on pool bets that are not wholly on horse "
        "or dog racing, charged pool betting duty (Finance Act 2014 ss.143, "
        "144), after losses brought forward. Leave out pools for community "
        "benefit and lotteries, which are not charged this duty; racing "
        "pools go in firm_fixed_odds_betting_profits. Only the operator "
        "liable for the duty supplies it. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2014/26/section/143",
        "https://www.legislation.gov.uk/ukpga/2014/26/section/144",
    )
