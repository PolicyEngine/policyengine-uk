from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments

# Rate key under gov.hmrc.gambling_duty.general_betting.rates: the input it
# is charged on.
BASES = {
    "fixed_odds": "firm_fixed_odds_betting_profits",
    "remote": "firm_remote_betting_profits",
    "financial_spread": "firm_financial_spread_betting_profits",
    "other_spread": "firm_other_spread_betting_profits",
    "exchange_commission": "firm_betting_exchange_commission",
}


class firm_general_betting_duty(Variable):
    value_type = float
    entity = Firm
    label = "General betting duty on the firm"
    documentation = (
        "General betting duty, which the bookmaker or the provider of a "
        "betting exchange pays (Finance Act 2014 s.142): each input times "
        "its rate under gov.hmrc.gambling_duty.general_betting.rates, the "
        "rates household general_betting_duty reads. Rates are day-weighted "
        "over the year from 6 April to 5 April, so 2026-27 holds 5 days of "
        "the 25% rate on remote bets that starts on 1 April 2027 (s.127A). "
        "Each input counts as at least 0, because from 1 April 2027 each "
        "class of bet has its own floor at nil. Until 31 March 2027 the Act "
        "has one class for shop and remote bets (s.127), so a loss on one "
        "must be set against the other in the inputs; racing pools, spread "
        "bets and exchanges are separate throughout. Not modelled: years "
        "before 2024-25 (0), losses carried forward (the inputs are after "
        "them). The horserace betting levy and the statutory gambling levy "
        "are separate: see firm_horserace_betting_levy and firm_gambling_levy. "
        "The firm is the liable bookmaker wherever it is established, so a "
        "table of UK firms misses remote bookmakers abroad."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2014/26/part/3/chapter/1",
        "https://www.legislation.gov.uk/ukpga/2014/26/section/142",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/87",
    )

    def formula_2024(firm, period, parameters):
        bases = {rate: max_(firm(base, period), 0) for rate, base in BASES.items()}
        total = 0
        for rates, share in fiscal_year_segments(
            parameters.gov.hmrc.gambling_duty.general_betting.rates, period.start.year
        ):
            for rate, base in bases.items():
                total += base * getattr(rates, rate) * share
        return total
