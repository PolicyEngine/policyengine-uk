from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# component: (quantity input, firm-supplied rate input)
COMPONENTS = {
    "pigs_producer": ("firm_ahdb_pigs_producer_head", "firm_ahdb_pigs_producer_rate"),
    "pigs_slaughterer": (
        "firm_ahdb_pigs_slaughterer_head",
        "firm_ahdb_pigs_slaughterer_rate",
    ),
}


class firm_ahdb_pork_levy(Variable):
    value_type = float
    entity = Firm
    label = "AHDB levy: pork"
    documentation = (
        "AHDB levy: pork the firm bears in England (Agriculture and "
        "Horticulture Development Board Order 2008 (SI 2008/576)): for each "
        "component, the firm-supplied quantity (per head) times the "
        "firm-supplied rate, capped at the maximum in Sch 3 para 3(8). The rate "
        "is set by the Agriculture and Horticulture Development Board and "
        "approved by the appropriate authority (Agriculture and Horticulture "
        "Development Board Order 2008, SI 2008/576, art 6(4)), so it is "
        "supplied by the firm; not a computed rule. Legal maxima: pigs producer "
        "£1.075; pigs slaughterer or exporter £0.275. AHDB's published rates "
        "from 1 April 2024 (later rates are only in a PDF, not read) "
        "(https://ahdb.org.uk/levy-increase-april-2024): pigs producer £1.02; "
        "pigs slaughterer or exporter £0.24. Incidence: the slaughterer or "
        "exporter pays both parts to the body; the producer part is treated as "
        "the producer's cost (how it is recovered from the producer was not "
        "read); supply the producer quantity only for animals the firm "
        "produced, so a slaughterhouse does not count the producer levy it "
        "passes on. Not modelled: exemptions, reductions for administrative "
        "costs, late-payment rates and the levy's redistribution between "
        "nations."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2008/576/article/6",
        "https://www.legislation.gov.uk/uksi/2008/576/schedule/3/part/2",
        "https://ahdb.org.uk/levy-increase-april-2024",
    )

    def formula(firm, period, parameters):
        maximum = parameters(period).gov.defra.ahdb.maximum_rate.pork
        total = 0
        for component, (quantity, rate) in COMPONENTS.items():
            capped_rate = min_(max_(firm(rate, period), 0), maximum[component])
            total = total + max_(firm(quantity, period), 0) * capped_rate
        return total
