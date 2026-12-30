from policyengine_uk.model_api import *
from policyengine_uk.utils.alcohol_duty import alcohol_duty_segments, old_cider_duty


class sparkling_cider_duty(Variable):
    value_type = float
    entity = Household
    definition_period = YEAR
    unit = GBP
    label = "Alcohol duty on sparkling cider"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2023/30/schedule/7",
        "https://www.legislation.gov.uk/ukpga/1979/4/section/62",
    )

    def formula_2015(household, period, parameters):
        p = parameters(period).gov.hmrc.alcohol_duty
        litres = max_(household("sparkling_cider_litres", period), 0)
        abv = clip(household("sparkling_cider_abv", period), 0, 1)
        draught = clip(household("sparkling_cider_draught_share", period), 0, 1)
        total = 0
        for rates, share in alcohol_duty_segments(parameters, period.start.year):
            if not rates.charged_on_strength:
                total += litres * old_cider_duty(rates, p, abv, sparkling=True) * share
                continue
            standard = where(abv <= p.sparkling_cider_abv, rates.cider, rates.other)
            draught_rate = where(
                abv <= p.sparkling_cider_abv, rates.draught_cider, rates.draught_other
            )
            rate = select(
                [
                    abv <= p.taxable_abv,
                    abv < p.standard_abv,
                    abv < p.high_abv,
                    abv <= p.spirits_abv,
                ],
                [
                    0,
                    rates.low * (1 - draught) + rates.draught_low * draught,
                    standard * (1 - draught) + draught_rate * draught,
                    rates.high,
                ],
                default=rates.spirits,
            )
            strength = abv
            total += litres * strength * rate * share
        return total
