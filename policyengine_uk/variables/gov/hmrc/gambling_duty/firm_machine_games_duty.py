from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments


class firm_machine_games_duty(Variable):
    value_type = float
    entity = Firm
    label = "Machine games duty on the firm"
    documentation = (
        "Machine games duty, which the firm responsible for the premises "
        "pays (Finance Act 2012 Sch. 24 paras 11, 12): net takings from "
        "each type of machine times its rate, summed (para 6(2)), with a "
        "negative sum treated as nil (para 10). So a loss on one type of "
        "machine reduces the duty on the others, where household "
        "machine_games_duty, which reads the same "
        "gov.hmrc.gambling_duty.machine_games rates, floors each type at 0 "
        "and caps the higher-stake part at the standard-rate takings. The "
        "sum is day-weighted from 6 April to 5 April; a negative amount "
        "before a rate change reduces the duty after it (para 10(1)(b)). "
        "The higher-stake part of the standard-rate takings moves to the "
        "higher rate from 1 April 2027 (Finance Bill 2026-27, not yet law). "
        "Not modelled: years before 2024-25 (0), a negative amount of duty "
        "carried forward to the next year, and the move of liability to the "
        "supplier of some machines announced from 1 April 2028."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2012/14/schedule/24/paragraph/6",
        "https://www.legislation.gov.uk/ukpga/2012/14/schedule/24/paragraph/9",
        "https://www.legislation.gov.uk/ukpga/2012/14/schedule/24/paragraph/10",
        "https://www.legislation.gov.uk/ukpga/2012/14/schedule/24/paragraph/11",
        "https://www.gov.uk/government/publications/budget-2026-overview-of-tax-legislation-and-rates-ootlar/budget-2026-overview-of-tax-legislation-and-rates-ootlar",
    )

    def formula_2024(firm, period, parameters):
        lower = firm("firm_machine_games_lower_rate_net_takings", period)
        standard = firm("firm_machine_games_standard_rate_net_takings", period)
        higher = firm("firm_machine_games_higher_rate_net_takings", period)
        higher_stake = firm(
            "firm_machine_games_standard_rate_higher_stake_net_takings", period
        )
        machine_games = parameters.gov.hmrc.gambling_duty.machine_games
        schedule = {
            **machine_games.rates.children,
            "higher_stake_at_higher_rate": (
                machine_games.children["higher_stake_machines_at_higher_rate"]
            ),
        }
        total, carried = 0, 0
        for rates, share in fiscal_year_segments(schedule, period.start.year):
            higher_stake_rate = (
                rates.higher if rates.higher_stake_at_higher_rate else rates.standard
            )
            duty = (
                lower * rates.lower
                + standard * rates.standard
                + higher_stake * (higher_stake_rate - rates.standard)
                + higher * rates.higher
            )
            due = duty * share + carried
            total += max_(due, 0)
            carried = min_(due, 0)
        return total
