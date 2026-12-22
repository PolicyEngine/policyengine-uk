from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_lfass_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Less Favoured Area Support Scheme payments received by the firm"
    documentation = (
        "Scotland's Less Favoured Area Support Scheme. The Scottish "
        "Government pays it from Exchequer funds (the devolved budget). "
        "Formula, under gov.scottish_government.agriculture.lfass, with "
        "inputs floored at 0: eligible hectares in grazing categories A to D "
        "(firm_lfass_grazing_category_a_hectares to _d_) are summed and "
        "tapered by degressivity (in full to 4,000 ha, 90% to 10,000 ha, 75% "
        "above); ASSUMPTION: the taper is applied in proportion to each "
        "category, an allocation the guidance does not state. Each "
        "category's tapered hectares are multiplied by its grazing "
        "multiplier (0.167, 0.333, 0.667, 0.8), by the enterprise mix "
        "multiplier set by firm_lfass_cattle_livestock_unit_share (1.0 below "
        "10% cattle, 1.35 to under 50%, 1.7 at 50% or more), and by the "
        "rate for the category's group (A/B or C/D) in the holding's "
        "fragility area (firm_lfass_fragility_area). A firm with at least 3 "
        "eligible hectares gets the larger of that sum and the £385 minimum "
        "payment; below 3 ha it gets nothing. The model year reads the "
        "scheme (calendar) year. Rates are verified from 2021 (the 2018 "
        "rates), so the rule gives 0 before 2021 (not a finding that nothing "
        "was paid); nothing is published for 2027, so the rates are carried "
        "forward, not a forecast. Not modelled: the stocking-density "
        "restriction, which the hectare inputs already apply; a holding "
        "spread over more than one fragility area (ASSUMPTION: one area per "
        "holding); budget-driven cuts to "
        "the provisional rates; and penalties. The payment is a taxable "
        "trading receipt; it is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.ruralpayments.org/topics/all-schemes/lfass/less-favoured-area-support-scheme-full-guidance/"

    def formula(firm, period, parameters):
        p = parameters(period).gov.scottish_government.agriculture.lfass
        hectares = {
            category: max_(
                firm(f"firm_lfass_grazing_category_{category}_hectares", period), 0
            )
            for category in ("a", "b", "c", "d")
        }
        total = sum(hectares.values())
        counted = p.degressivity.calc(total)
        taper = where(total > 0, counted / where(total > 0, total, 1), 0)
        share = clip(firm("firm_lfass_cattle_livestock_unit_share", period), 0, 1)
        mix = p.enterprise_mix_multiplier.calc(share)
        area = firm("firm_lfass_fragility_area", period)
        areas = area.possible_values

        def rate_for(group):
            return select(
                [
                    area == areas.FRAGILE_MAINLAND,
                    area == areas.VERY_FRAGILE_ISLAND,
                ],
                [group.fragile_mainland, group.very_fragile_island],
                default=group.standard,
            )

        rate_ab = rate_for(p.rate.ab)
        rate_cd = rate_for(p.rate.cd)
        m = p.grazing_multiplier
        adjusted_ab = hectares["a"] * m.a + hectares["b"] * m.b
        adjusted_cd = hectares["c"] * m.c + hectares["d"] * m.d
        amount = taper * mix * (adjusted_ab * rate_ab + adjusted_cd * rate_cd)
        return where(
            total >= p.minimum_eligible_area,
            max_(amount, p.minimum_payment),
            0,
        )
