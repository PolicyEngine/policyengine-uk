from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_bingo_promotion_profits(Variable):
    value_type = float
    entity = Firm
    label = "Promoter's bingo promotion profits"
    documentation = (
        "The promoter's bingo promotion profits charged bingo duty: bingo "
        "receipts less expenditure on winnings (Betting and Gaming Duties Act "
        "1981 s.17(3)), after the exemptions in Schedule 3 and after losses "
        "carried forward, summed over the accounting periods in the year. "
        "Leave out bingo that is not charged, such as wholly remote bingo "
        "that is not licensed bingo (s.17(2A)). Bingo duty was abolished from "
        "1 April 2026 (Finance Act 2026 s.88). Only the promoter liable for "
        "the duty supplies it. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1981/63/section/17/2024-04-06",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/88",
    )
