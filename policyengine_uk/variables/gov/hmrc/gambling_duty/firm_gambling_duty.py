from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_gambling_duty(Variable):
    value_type = float
    entity = Firm
    label = "Gambling duties on the firm"
    documentation = (
        "The gambling duties the firm pays as operator: general betting "
        "duty, pool betting duty, remote gaming duty, machine games duty, "
        "gaming duty, lottery duty and bingo duty, from 2024-25 (0 before). "
        "Bingo duty ends with its abolition on 1 April 2026 (Finance Act "
        "2026 s.88). Household "
        "gambling_duty already taxes the same money, at the same rates or, "
        "for casinos, an average rate, so this is never added to gov_tax. A "
        "reform to a shared rate reaches households through household "
        "gambling_duty only. Two reforms reach no household: one to the "
        "casino bands, which household gaming_duty does not read, and any "
        "effect that comes through a loss on one type of gaming machine "
        "reducing the duty on another. The horserace betting levy and the "
        "statutory gambling levy are not duties and are not in this total: "
        "see firm_horserace_betting_levy and firm_gambling_levy. The firm is "
        "the liable operator "
        "wherever it is established, so a table of UK firms misses remote "
        "operators abroad."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2014/26/part/3",
        "https://www.legislation.gov.uk/ukpga/2012/14/schedule/24",
        "https://www.legislation.gov.uk/ukpga/1997/16/section/11",
        "https://www.legislation.gov.uk/ukpga/1993/34/section/24",
        "https://www.legislation.gov.uk/ukpga/1981/63/section/17/2024-04-06",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/88",
    )
    adds = [
        "firm_general_betting_duty",
        "firm_pool_betting_duty",
        "firm_remote_gaming_duty",
        "firm_machine_games_duty",
        "firm_gaming_duty",
        "firm_lottery_duty",
        "firm_bingo_duty",
    ]
