from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# component: quantity input
QUANTITIES = {
    "cereal_grower": "firm_ahdb_cereal_grower_tonnes",
    "cereal_buyer": "firm_ahdb_cereal_buyer_tonnes",
    "cereal_processor_feed": "firm_ahdb_cereal_processor_feed_tonnes",
    "cereal_processor_other": "firm_ahdb_cereal_processor_other_tonnes",
    "oilseed_grower": "firm_ahdb_oilseed_grower_tonnes",
}


class firm_ahdb_cereals_and_oilseeds_levy(Variable):
    value_type = float
    entity = Firm
    label = "AHDB levy: cereals and oilseeds"
    documentation = (
        "AHDB levy: cereals and oilseeds the firm bears in the United Kingdom "
        "(Agriculture and Horticulture Development Board Order 2008 (SI "
        "2008/576)): for each component, the firm-supplied quantity (per tonne) "
        "times the rate AHDB publishes, capped at the legal maximum in Sch 3 "
        "para 11. The rate is set by the Agriculture and Horticulture "
        "Development Board and approved by the appropriate authority "
        "(Agriculture and Horticulture Development Board Order 2008, SI "
        "2008/576, art 6(4)); it is coded from the body's own page. AHDB's "
        "rates from 1 April 2024 (https://ahdb.org.uk/levy-increase-april-2024) "
        "and its 2025/26 rates from 1 April 2025, unchanged (AHDB levy rates "
        "for 2025/26, linked from https://ahdb.org.uk/levy-information); "
        "carried forward, no 2026/27 schedule found. Before April 2024 the "
        "page's previous rates apply, back-filled from 1 April 2008 (their "
        "start date was not read; Fable ruling, council and board rates). "
        "Rates: cereal grower 58p; cereal buyer 4.8p; cereal processor feed "
        "5.8p; cereal processor other 12p; oilseed grower 94p. Legal maxima: "
        "cereal grower 60p; cereal buyer 5p; cereal processor feed 6p; cereal "
        "processor other 12p; oilseed grower 98p. The last published rate is "
        "carried forward flat (carried forward, not a forecast). Incidence: the "
        "grower and oilseed levies are deducted from the price by the buyer, "
        "who pays them over; supply them only as the grower. Not modelled: "
        "exemptions, reductions for administrative costs, late-payment rates "
        "and the levy's redistribution between nations."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2008/576/article/6",
        "https://www.legislation.gov.uk/uksi/2008/576/schedule/3/part/3",
        "https://ahdb.org.uk/levy-increase-april-2024",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.defra.ahdb.rate.cereals_and_oilseeds
        maximum = parameters(period).gov.defra.ahdb.maximum_rate.cereals_and_oilseeds
        total = 0
        for component, quantity in QUANTITIES.items():
            capped_rate = min_(rate[component], maximum[component])
            total = total + max_(firm(quantity, period), 0) * capped_rate
        return total
