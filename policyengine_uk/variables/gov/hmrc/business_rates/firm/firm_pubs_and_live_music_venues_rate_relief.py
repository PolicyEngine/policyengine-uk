from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.firm_business_rates import (
    bills_after_small_business_reliefs,
    characteristics,
    property_values,
    total_over_properties,
)


class firm_pubs_and_live_music_venues_rate_relief(Variable):
    value_type = float
    entity = Firm
    label = "Pubs and live music venues business rates relief of the firm"
    documentation = (
        "Relief for occupied pubs and live music venues in England: 15% in "
        "2026-27 and 35% in 2027-28 and 2028-29, except that live music "
        "venues (not pubs) with rateable value of £1m or more stay at 15%. "
        "The model applies it to the bill left after charitable, small "
        "business, Supporting Small Business and RHL relief (the order is an "
        "assumption); the reliefs in RESIDUAL_RELIEFS come after it, which "
        "gives the same total while they are shares of the bill. Social "
        "clubs, covered from 2027-28, use firm_is_pub_or_live_music_venue."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.gov.uk/apply-for-business-rate-relief/pubs-and-live-music-venues-relief",
        "https://www.gov.uk/government/publications/82026-details-of-the-budget-package-and-the-multipliers-for-20272028/82026-details-of-the-budget-package-and-the-multipliers-for-20272028",
    ]
    defined_for = "firm_property_occupied"

    def formula(firm, period, parameters):
        p = parameters(
            period
        ).gov.hmrc.business_rates.reliefs.pubs_and_live_music_venues
        bill = firm("firm_business_rates_before_other_reliefs", period)
        other_reliefs = add(
            firm,
            period,
            [
                "firm_charitable_rate_relief",
                "firm_small_business_rate_relief",
                "firm_supporting_small_business_relief",
                "firm_retail_hospitality_leisure_rate_relief",
            ],
        )
        remaining = max_(bill - other_reliefs, 0)
        facts = characteristics(firm, period)
        values = property_values(firm, period, facts)
        is_live_music_venue = firm("firm_is_live_music_venue", period)
        large_live_music_venue = is_live_music_venue & (
            values >= p.large_venue_threshold
        )
        rates = where(large_live_music_venue, p.large_venue_rate, p.rate)
        # With several properties the rate is an average, weighted by what is
        # left of each bill. Charitable and RHL relief take the same share of
        # each, so they do not change the weights.
        bills = bills_after_small_business_reliefs(firm, period, parameters)
        average_rate = total_over_properties(facts, bills * rates) / max_(
            total_over_properties(facts, bills), 1
        )
        rate = where(facts.by_property, average_rate, rates[0])
        is_venue = firm("firm_is_pub_or_live_music_venue", period)
        in_england = firm("firm_rates_in_england", period)
        return where(is_venue & in_england, remaining * rate, 0)
