from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments


class firm_bingo_duty(Variable):
    value_type = float
    entity = Firm
    label = "Bingo duty on the firm"
    documentation = (
        "Bingo duty, which the promoter pays (Betting and Gaming Duties Act "
        "1981 s.17(4)): bingo promotion profits, floored at 0, times the "
        "gov.hmrc.gambling_duty.bingo.rate that household bingo_duty reads, "
        "day-weighted over the year from 6 April to 5 April. Finance Act 2026 "
        "s.88 abolished the duty from 1 April 2026, so 2025-26 charges 360 of "
        "365 days and later years give 0. A firm that supplies only its "
        "profits to 31 March 2026 gets a 2025-26 figure 1.4% low, as on the "
        "household side. Not modelled: years before 2024-25 (0), losses "
        "carried forward (the input is after them) and the rule that no duty "
        "is charged below £1 (s.17(5))."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1981/63/section/17/2024-04-06",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/88",
    )

    def formula_2024(firm, period, parameters):
        profits = max_(firm("firm_bingo_promotion_profits", period), 0)
        total = 0
        for rates, share in fiscal_year_segments(
            parameters.gov.hmrc.gambling_duty.bingo, period.start.year
        ):
            total += profits * rates.rate * share
        return total
