from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# component: (quantity input, firm-supplied rate input)
COMPONENTS = {
    "cattle_producer": (
        "firm_hcc_cattle_producer_head",
        "firm_hcc_cattle_producer_rate",
    ),
    "cattle_slaughterer": (
        "firm_hcc_cattle_slaughterer_head",
        "firm_hcc_cattle_slaughterer_rate",
    ),
    "calves_producer": (
        "firm_hcc_calves_producer_head",
        "firm_hcc_calves_producer_rate",
    ),
    "calves_slaughterer": (
        "firm_hcc_calves_slaughterer_head",
        "firm_hcc_calves_slaughterer_rate",
    ),
    "sheep_producer": ("firm_hcc_sheep_producer_head", "firm_hcc_sheep_producer_rate"),
    "sheep_slaughterer": (
        "firm_hcc_sheep_slaughterer_head",
        "firm_hcc_sheep_slaughterer_rate",
    ),
    "pigs_producer": ("firm_hcc_pigs_producer_head", "firm_hcc_pigs_producer_rate"),
    "pigs_slaughterer": (
        "firm_hcc_pigs_slaughterer_head",
        "firm_hcc_pigs_slaughterer_rate",
    ),
}


class firm_hcc_levy(Variable):
    value_type = float
    entity = Firm
    label = "Welsh red meat levy (Hybu Cig Cymru)"
    documentation = (
        "Welsh red meat levy (Hybu Cig Cymru) the firm bears in Wales (Red Meat "
        "Industry (Wales) Measure 2010 Sch 2): for each component, the "
        "firm-supplied quantity (per head) times the firm-supplied rate, capped "
        "at the maximum in paras 5 and 6. The rate is determined by the Welsh "
        "Ministers and collected by Hybu Cig Cymru (Red Meat Industry (Wales) "
        "Measure 2010 Sch 2 para 3), so it is supplied by the firm; not a "
        "computed rule. Legal maxima: cattle producer £6.91; cattle slaughterer "
        "or exporter £2.12; calves producer £0.50; calves slaughterer or "
        "exporter £0.50; sheep producer £1.00; sheep slaughterer or exporter "
        "£0.32; pigs producer £1.67; pigs slaughterer or exporter £0.40. HCC's "
        "published rates from 1 April 2026 "
        "(https://meatpromotion.wales/en/?p=1597): cattle producer £5.30; "
        "cattle slaughterer or exporter £1.62; calves producer £0.10; calves "
        "slaughterer or exporter £0.10; sheep producer £0.77; sheep slaughterer "
        "or exporter £0.25; pigs producer £1.29; pigs slaughterer or exporter "
        "£0.30. Incidence: the slaughterer or exporter pays both parts to the "
        "body; the producer part is treated as the producer's cost (how it is "
        "recovered from the producer was not read); supply the producer "
        "quantity only for animals the firm produced, so a slaughterhouse does "
        "not count the producer levy it passes on. Not modelled: exemptions, "
        "reductions for administrative costs, late-payment rates and the levy's "
        "redistribution between nations."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/mwa/2010/3/schedule/2/part/1",
        "https://www.legislation.gov.uk/mwa/2010/3/schedule/2/part/1",
        "https://meatpromotion.wales/en/?p=1597",
    )

    def formula(firm, period, parameters):
        maximum = parameters(period).gov.welsh_government.red_meat_levy.maximum_rate
        total = 0
        for component, (quantity, rate) in COMPONENTS.items():
            capped_rate = min_(max_(firm(rate, period), 0), maximum[component])
            total = total + max_(firm(quantity, period), 0) * capped_rate
        return total
