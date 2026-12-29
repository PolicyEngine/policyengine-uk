from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# Rate key under gov.dcms.gambling_levy.rate: the input it is charged on.
LEVIABLE_AMOUNTS = {
    "remote_and_software": "firm_gambling_levy_amount_remote_and_software",
    "non_remote_betting_and_casino": (
        "firm_gambling_levy_amount_non_remote_betting_and_casino"
    ),
    "arcade_bingo_and_on_course": (
        "firm_gambling_levy_amount_arcade_bingo_and_on_course"
    ),
    "lottery_pool_and_family_centre": (
        "firm_gambling_levy_amount_lottery_pool_and_family_centre"
    ),
}


class firm_gambling_levy(Variable):
    value_type = float
    entity = Firm
    label = "Statutory gambling levy on the firm"
    documentation = (
        "The statutory gambling levy, which every holder of a Gambling "
        "Commission operating licence pays to the Commission (Gambling Levy "
        "Regulations 2025 reg 3): each leviable amount, floored at 0, times "
        "its rate under gov.dcms.gambling_levy.rate (reg 4(2) to (5)). The "
        "year holds the levy period beginning 1 April, read at 30 April; the "
        "levy is paid before 1 October of the next year (reg 5). Great "
        "Britain only; the National Lottery is outside the levy. Not "
        "modelled: 2024-25 and earlier (0), because the first levy period ran "
        "for 9 months from 1 July 2024 (12 months from 1 April 2024 for "
        "society lotteries) and reg 4(6) raises the levy on it by a third for "
        "every licence but society lotteries, which one input per rate "
        "cannot carry; and the rule that no levy is paid when it is £10 or "
        "less (reg 3(2)), which applies to each licence. Operators "
        "established abroad hold licences too, so a table of UK firms misses "
        "them."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2025/213/regulation/2/made",
        "https://www.legislation.gov.uk/uksi/2025/213/regulation/3/made",
        "https://www.legislation.gov.uk/uksi/2025/213/regulation/4/made",
        "https://www.legislation.gov.uk/uksi/2025/213/regulation/5/made",
    )

    def formula_2025(firm, period, parameters):
        p = parameters(period).gov.dcms.gambling_levy.rate
        total = 0
        for rate, amount in LEVIABLE_AMOUNTS.items():
            total += max_(firm(amount, period), 0) * getattr(p, rate)
        return total
