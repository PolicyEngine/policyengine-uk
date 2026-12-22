from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# component: (quantity input, firm-supplied rate input)
COMPONENTS = {
    "cattle_producer": (
        "firm_ahdb_cattle_producer_head",
        "firm_ahdb_cattle_producer_rate",
    ),
    "cattle_slaughterer": (
        "firm_ahdb_cattle_slaughterer_head",
        "firm_ahdb_cattle_slaughterer_rate",
    ),
    "calves_producer": (
        "firm_ahdb_calves_producer_head",
        "firm_ahdb_calves_producer_rate",
    ),
    "calves_slaughterer": (
        "firm_ahdb_calves_slaughterer_head",
        "firm_ahdb_calves_slaughterer_rate",
    ),
    "sheep_producer": (
        "firm_ahdb_sheep_producer_head",
        "firm_ahdb_sheep_producer_rate",
    ),
    "sheep_slaughterer": (
        "firm_ahdb_sheep_slaughterer_head",
        "firm_ahdb_sheep_slaughterer_rate",
    ),
}


class firm_ahdb_beef_and_lamb_levy(Variable):
    value_type = float
    entity = Firm
    label = "AHDB levy: beef and lamb"
    documentation = (
        "AHDB levy: beef and lamb the firm bears in England (Agriculture and "
        "Horticulture Development Board Order 2008 (SI 2008/576)): for each "
        "component, the firm-supplied quantity (per head) times the "
        "firm-supplied rate, capped at the maximum in Sch 3 para 3(8). The rate "
        "is set by the Agriculture and Horticulture Development Board and "
        "approved by the appropriate authority (Agriculture and Horticulture "
        "Development Board Order 2008, SI 2008/576, art 6(4)), so it is "
        "supplied by the firm; not a computed rule. Legal maxima: cattle "
        "producer £5.25; cattle slaughterer or exporter £1.75; calves producer "
        "£0.50; calves slaughterer or exporter £0.50; sheep producer £0.75; "
        "sheep slaughterer or exporter £0.25. AHDB's published rates from 1 "
        "April 2024 (later rates are only in a PDF, not read) "
        "(https://ahdb.org.uk/levy-increase-april-2024): cattle producer £5.06; "
        "cattle slaughterer or exporter £1.69; calves producer £0.10; calves "
        "slaughterer or exporter £0.10; sheep producer £0.75; sheep slaughterer "
        "or exporter £0.25. Incidence: the slaughterer or exporter pays both "
        "parts to the body; the producer part is treated as the producer's cost "
        "(how it is recovered from the producer was not read); supply the "
        "producer quantity only for animals the firm produced, so a "
        "slaughterhouse does not count the producer levy it passes on. Not "
        "modelled: exemptions, reductions for administrative costs, "
        "late-payment rates and the levy's redistribution between nations."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2008/576/article/6",
        "https://www.legislation.gov.uk/uksi/2008/576/schedule/3/part/2",
        "https://ahdb.org.uk/levy-increase-april-2024",
    )

    def formula(firm, period, parameters):
        maximum = parameters(period).gov.defra.ahdb.maximum_rate.beef_and_lamb
        total = 0
        for component, (quantity, rate) in COMPONENTS.items():
            capped_rate = min_(max_(firm(rate, period), 0), maximum[component])
            total = total + max_(firm(quantity, period), 0) * capped_rate
        return total
