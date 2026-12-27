from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_machine_games_standard_rate_higher_stake_net_takings(Variable):
    value_type = float
    entity = Firm
    label = "Higher-stake part of net takings from standard-rate gaming machines"
    documentation = (
        "The part of firm_machine_games_standard_rate_net_takings from "
        "machines with a maximum charge to play above £1 or a maximum prize "
        "above £100. It is a part of that input, not an addition to it. May "
        "be negative, or above that input where the other standard-rate "
        "machines lose money. These takings are announced to move from the "
        "standard to the higher rate of machine games duty on 1 April 2027 "
        "(Budget 2026, Finance Bill 2026-27, not yet law). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.gov.uk/government/publications/budget-2026-overview-of-tax-legislation-and-rates-ootlar/budget-2026-overview-of-tax-legislation-and-rates-ootlar",
        "https://www.gov.uk/government/publications/machine-games-duty-changes-to-stake-and-prize-thresholds/machine-games-duty-increasing-the-rate-on-higher-stake-and-prize-machines",
        "https://www.legislation.gov.uk/ukpga/2012/14/schedule/24/paragraph/5",
    )
