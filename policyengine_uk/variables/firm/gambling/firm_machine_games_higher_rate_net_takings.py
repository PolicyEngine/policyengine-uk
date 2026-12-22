from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_machine_games_higher_rate_net_takings(Variable):
    value_type = float
    entity = Firm
    label = "Net takings from higher-rate gaming machines"
    documentation = (
        "Takings less payouts in the year from type 3 machines, on which a "
        "dutiable game can cost more than £5, charged machine games duty at "
        "the higher rate (Finance Act 2012 Sch. 24 paras 5 to 9). May be "
        "negative: a loss on one type of machine reduces the duty on the "
        "others. Only the firm liable for the machines supplies it (paras "
        "11, 12). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2012/14/schedule/24/paragraph/5",
        "https://www.legislation.gov.uk/ukpga/2012/14/schedule/24/paragraph/7",
        "https://www.legislation.gov.uk/ukpga/2012/14/schedule/24/paragraph/11",
    )
