from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments


class firm_pool_betting_duty(Variable):
    value_type = float
    entity = Firm
    label = "Pool betting duty on the firm"
    documentation = (
        "Pool betting duty, which the bookmaker pays (Finance Act 2014 "
        "s.151): profits on pool bets other than racing pools, floored at 0, "
        "times the gov.hmrc.gambling_duty.pool_betting.rate that household "
        "pool_betting_duty reads, day-weighted over the year from 6 April to "
        "5 April. Pools on horse or dog racing pay general betting duty. Not "
        "modelled: years before 2024-25 (0) and losses carried forward (the "
        "input is after them)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2014/26/section/144",
        "https://www.legislation.gov.uk/ukpga/2014/26/section/151",
    )

    def formula_2024(firm, period, parameters):
        profits = max_(firm("firm_pool_betting_profits", period), 0)
        total = 0
        for rates, share in fiscal_year_segments(
            parameters.gov.hmrc.gambling_duty.pool_betting, period.start.year
        ):
            total += profits * rates.rate * share
        return total
