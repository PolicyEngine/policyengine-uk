from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# The bands apply to an accounting period of six months from 1 April or 1
# October (Finance Act 1997 s.15(3)).
ACCOUNTING_PERIODS_IN_YEAR = 2


class firm_gaming_duty(Variable):
    value_type = float
    entity = Firm
    label = "Gaming duty on the firm"
    documentation = (
        "Gaming duty on casinos, for which the firm that provides the "
        "premises or organises the gaming is liable (Finance Act 1997 "
        "s.12). The bands in "
        "gov.hmrc.gambling_duty.gaming.normal_six_month_bands apply to the "
        "gross gaming yield of each casino in each six months (s.11). A "
        "firm record holds the year's yield and the number of casinos, so "
        "the yield is split equally: duty = 2 x premises x bands(yield / (2 "
        "x premises)). The marginal rates rise, so this is the lowest duty "
        "for that yield, and unequal casinos or half-years pay more: two "
        "casinos with £30m and £10m pay £11.17m, against £10.54m here (5.7% "
        "less). A casino open in only one half-year also pays more than "
        "this. Split a firm with unequal casinos into rows. The bands are "
        "read once a year, at 30 April; they change on 1 April if at all, "
        "and are frozen to 31 March 2028 (Budget 2026). A negative yield "
        "counts as 0 by premises (s.11(10ZA)): the input leaves out a "
        "casino that has one, and a negative total counts as 0 here. "
        "Household gaming_duty does not read the bands, but an average rate "
        "(household.consumption.gambling.casino_effective_rate), so a "
        "reform to the bands moves this duty and no household tax. Not "
        "modelled: years before 2024-25 (0), losses carried forward (the "
        "input is after them), accounting periods of other lengths, and the "
        "50% rate on unregistered gaming."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1997/16/section/11",
        "https://www.legislation.gov.uk/ukpga/1997/16/section/12",
        "https://www.legislation.gov.uk/ukpga/1997/16/section/15",
        "https://www.legislation.gov.uk/ukpga/1997/16/schedule/1/paragraph/9",
        "https://www.gov.uk/government/publications/budget-2026-overview-of-tax-legislation-and-rates-ootlar/budget-2026-overview-of-tax-legislation-and-rates-ootlar",
    )

    def formula_2024(firm, period, parameters):
        bands = parameters(period).gov.hmrc.gambling_duty.gaming.normal_six_month_bands
        gaming_yield = max_(firm("firm_casino_gross_gaming_yield", period), 0)
        premises = max_(firm("firm_casino_premises", period), 1)
        premises_periods = premises * ACCOUNTING_PERIODS_IN_YEAR
        return premises_periods * bands.calc(gaming_yield / premises_periods)
