from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.firm_business_rates import (
    bills_before_other_reliefs,
    characteristics,
    property_values,
    scotland_small_business_or_charitable_relief,
    total_over_properties,
    transitional_bills,
)
from policyengine_uk.variables.firm.business_rates.firm_rates_relief_property_class import (
    FirmRatesReliefPropertyClass,
)


class firm_scotland_hospitality_rates_relief(Variable):
    value_type = float
    entity = Firm
    label = "Scottish retail, hospitality and leisure rates relief of the firm"
    documentation = (
        "Hospitality relief (2025-26) and retail, hospitality and leisure "
        "relief (from 2026-27) in Scotland, for an occupied property in a "
        "class of firm_rates_relief_property_class. On the mainland it is a "
        "share of the gross rates of each property with rateable value at "
        "or below a limit: 40% for hospitality up to £51,000 in 2025-26 "
        "(SSI 2025/40 reg 4); 40% for hotels and hostels, restaurants, pubs "
        "and nightclubs and live music venues and 15% for other scheduled "
        "uses up to £100,000 in 2026-27 (SSI 2026/69 reg 4 and reg 4A, "
        "inserted by SSI 2026/135); and, announced in the Scottish Budget "
        "2027-28 for 2027-28 and 2028-29, 60% for pubs, nightclubs and live "
        "music venues, 40% for hotels and restaurants and 15% for the rest, "
        "with 20% above £100,000 for pubs and nightclubs and for live music "
        "venues up to £1m. Gross rates are the bill before other reliefs: "
        "the rateable value times the poundage, or the transitional limit "
        "where the transitional cap applies (SSI 2026/69 reg 4(7)). On an "
        "island or in the specified remote areas "
        "(firm_rates_on_scottish_island) a qualifying property pays nothing "
        "(SSI 2024/55; SSI 2026/69 reg 5), whatever its rateable value. "
        "Each property's relief is at most what is left after the Small "
        "Business Bonus Scheme or charitable relief, and after Small "
        "Business Transitional Relief, so the bill is not taken below nil. "
        "The firm's total is capped at £110,000 a year. Not modelled: the "
        "reference amount for altered property (reg 4(5)), the licence "
        "condition for short-term lets, the 1,500-capacity limit for music "
        "venues in 2025-26, subsidy control, the need to apply, and the "
        "2027-28 Bonus Scheme thresholds for RHL property and the exclusion "
        "of tobacco and vape shops."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2024/55/made",
        "https://www.legislation.gov.uk/ssi/2025/40/regulation/4/made",
        "https://www.legislation.gov.uk/ssi/2026/69/made",
        "https://www.legislation.gov.uk/ssi/2026/135/made",
        "https://www.gov.scot/publications/scottish-budget-2027-to-2028/pages/2/",
    )
    defined_for = "firm_property_occupied"

    def formula(firm, period, parameters):
        rates = parameters(period).gov.hmrc.business_rates
        p = rates.scotland.hospitality_relief
        facts = characteristics(firm, period)
        values = property_values(firm, period, facts)
        bills = bills_before_other_reliefs(firm, period, parameters)
        earlier_reliefs = scotland_small_business_or_charitable_relief(
            rates, facts, values, bills, firm("firm_rateable_value", period)
        )
        transitional = transitional_bills(firm, period, parameters)
        left = max_(bills - earlier_reliefs - transitional.small_business_relief, 0)

        property_class = firm("firm_rates_relief_property_class", period)
        live_music_venue = (
            property_class == FirmRatesReliefPropertyClass.LIVE_MUSIC_VENUE
        )
        above_limit_allowed = ~live_music_venue | (values <= p.live_music_venue_limit)
        mainland_rate = where(
            values <= p.rateable_value_limit,
            p.rate[property_class],
            where(above_limit_allowed, p.above_limit_rate[property_class], 0),
        )
        island_rate = p.island_rate[property_class]
        on_island = firm("firm_rates_on_scottish_island", period) & (island_rate > 0)
        relief = where(on_island, island_rate * left, min_(mainland_rate * bills, left))
        total = min_(total_over_properties(facts, relief), p.cap)
        return where(facts.scotland, total, 0)
