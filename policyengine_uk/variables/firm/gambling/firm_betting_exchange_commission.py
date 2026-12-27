from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_betting_exchange_commission(Variable):
    value_type = float
    entity = Firm
    label = "Commission charged by a betting exchange"
    documentation = (
        "The commission that a betting exchange charges UK persons, whether "
        "taken from winnings or otherwise, on bets determined in the year, "
        "charged general betting duty at the "
        "gov.hmrc.gambling_duty.general_betting.rates.exchange_commission "
        "rate. No deductions are allowed (Finance Act 2014 s.141(2)-(4)). "
        "Only the person who provides the exchange supplies it (s.142(4)). "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2014/26/section/141",
        "https://www.legislation.gov.uk/ukpga/2014/26/section/142",
    )
