from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments


class firm_remote_gaming_duty(Variable):
    value_type = float
    entity = Firm
    label = "Remote gaming duty on the firm"
    documentation = (
        "Remote gaming duty, which the gaming provider pays (Finance Act 2014 "
        "s.162): its profits on remote gaming, floored at 0, times the "
        "gov.hmrc.gambling_duty.remote_gaming.rate that household "
        "remote_gaming_duty reads, day-weighted over the year from 6 April to "
        "5 April. So 2025-26 holds 5 days of the 40% rate that started on 1 "
        "April 2026. Not modelled: years before 2024-25 (0) and losses "
        "carried forward (the input is after them). The duty follows the UK "
        "player, so a provider abroad is liable too, and a table of UK firms "
        "misses it."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2014/26/section/155",
        "https://www.legislation.gov.uk/ukpga/2014/26/section/162",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/86",
    )

    def formula_2024(firm, period, parameters):
        profits = max_(firm("firm_remote_gaming_profits", period), 0)
        total = 0
        for rates, share in fiscal_year_segments(
            parameters.gov.hmrc.gambling_duty.remote_gaming, period.start.year
        ):
            total += profits * rates.rate * share
        return total
