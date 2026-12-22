from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# component: quantity input
QUANTITIES = {
    "cattle_producer": "firm_ahdb_cattle_producer_head",
    "cattle_slaughterer": "firm_ahdb_cattle_slaughterer_head",
    "calves_producer": "firm_ahdb_calves_producer_head",
    "calves_slaughterer": "firm_ahdb_calves_slaughterer_head",
    "sheep_producer": "firm_ahdb_sheep_producer_head",
    "sheep_slaughterer": "firm_ahdb_sheep_slaughterer_head",
}


class firm_ahdb_beef_and_lamb_levy(Variable):
    value_type = float
    entity = Firm
    label = "AHDB levy: beef and lamb"
    documentation = (
        "AHDB levy: beef and lamb the firm bears in England (Agriculture and "
        "Horticulture Development Board Order 2008 (SI 2008/576)): for each "
        "component, the firm-supplied quantity (per head) times the rate AHDB "
        "publishes, capped at the legal maximum in Sch 3 para 3(8). The rate is "
        "set by the Agriculture and Horticulture Development Board and approved "
        "by the appropriate authority (Agriculture and Horticulture Development "
        "Board Order 2008, SI 2008/576, art 6(4)); it is coded from the body's "
        "own page. AHDB's rates from 1 April 2024 "
        "(https://ahdb.org.uk/levy-increase-april-2024) and its 2025/26 rates "
        "from 1 April 2025, unchanged (AHDB levy rates for 2025/26, linked from "
        "https://ahdb.org.uk/levy-information); carried forward, no 2026/27 "
        "schedule found. Before April 2024 the page's previous rates apply, "
        "back-filled from 1 April 2008 (their start date was not read; Fable "
        "ruling, council and board rates). Rates: cattle producer £5.06; cattle "
        "slaughterer or exporter £1.69; calves producer £0.10; calves "
        "slaughterer or exporter £0.10; sheep producer £0.75; sheep slaughterer "
        "or exporter £0.25. Legal maxima: cattle producer £5.25; cattle "
        "slaughterer or exporter £1.75; calves producer £0.50; calves "
        "slaughterer or exporter £0.50; sheep producer £0.75; sheep slaughterer "
        "or exporter £0.25; the sheep maxima were £0.60 and £0.20 before 14 "
        "October 2023 (SI 2023/1055 art 7(2)(d)), which the earlier rates do "
        "not exceed. The last published rate is carried forward flat (carried "
        "forward, not a forecast). Incidence: the slaughterer or exporter pays "
        "both parts to the body; the producer part is treated as the producer's "
        "cost (how it is recovered from the producer was not read); supply the "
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
        rate = parameters(period).gov.defra.ahdb.rate.beef_and_lamb
        maximum = parameters(period).gov.defra.ahdb.maximum_rate.beef_and_lamb
        total = 0
        for component, quantity in QUANTITIES.items():
            capped_rate = min_(rate[component], maximum[component])
            total = total + max_(firm(quantity, period), 0) * capped_rate
        return total
