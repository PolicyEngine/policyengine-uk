from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# component: (quantity input, firm-supplied rate input)
COMPONENTS = {
    "cereal_grower": ("firm_ahdb_cereal_grower_tonnes", "firm_ahdb_cereal_grower_rate"),
    "cereal_buyer": ("firm_ahdb_cereal_buyer_tonnes", "firm_ahdb_cereal_buyer_rate"),
    "cereal_processor_feed": (
        "firm_ahdb_cereal_processor_feed_tonnes",
        "firm_ahdb_cereal_processor_feed_rate",
    ),
    "cereal_processor_other": (
        "firm_ahdb_cereal_processor_other_tonnes",
        "firm_ahdb_cereal_processor_other_rate",
    ),
    "oilseed_grower": (
        "firm_ahdb_oilseed_grower_tonnes",
        "firm_ahdb_oilseed_grower_rate",
    ),
}


class firm_ahdb_cereals_and_oilseeds_levy(Variable):
    value_type = float
    entity = Firm
    label = "AHDB levy: cereals and oilseeds"
    documentation = (
        "AHDB levy: cereals and oilseeds the firm bears in the United Kingdom "
        "(Agriculture and Horticulture Development Board Order 2008 (SI "
        "2008/576)): for each component, the firm-supplied quantity (per tonne) "
        "times the firm-supplied rate, capped at the maximum in Sch 3 para 11. "
        "The rate is set by the Agriculture and Horticulture Development Board "
        "and approved by the appropriate authority (Agriculture and "
        "Horticulture Development Board Order 2008, SI 2008/576, art 6(4)), so "
        "it is supplied by the firm; not a computed rule. Legal maxima: cereal "
        "grower 60p; cereal buyer 5p; cereal processor feed 6p; cereal "
        "processor other 12p; oilseed grower 98p. AHDB's published rates from 1 "
        "April 2024 (later rates are only in a PDF, not read) "
        "(https://ahdb.org.uk/levy-increase-april-2024): cereal grower 58p; "
        "cereal buyer 4.8p; cereal processor feed 5.8p; cereal processor other "
        "12p; oilseed grower 94p. Incidence: the grower and oilseed levies are "
        "deducted from the price by the buyer, who pays them over; supply them "
        "only as the grower. Not modelled: exemptions, reductions for "
        "administrative costs, late-payment rates and the levy's redistribution "
        "between nations."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2008/576/article/6",
        "https://www.legislation.gov.uk/uksi/2008/576/schedule/3/part/3",
        "https://ahdb.org.uk/levy-increase-april-2024",
    )

    def formula(firm, period, parameters):
        maximum = parameters(period).gov.defra.ahdb.maximum_rate.cereals_and_oilseeds
        total = 0
        for component, (quantity, rate) in COMPONENTS.items():
            capped_rate = min_(max_(firm(rate, period), 0), maximum[component])
            total = total + max_(firm(quantity, period), 0) * capped_rate
        return total
