from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# component: (quantity input, firm-supplied rate input)
COMPONENTS = {
    "cattle_producer": (
        "firm_qms_cattle_producer_head",
        "firm_qms_cattle_producer_rate",
    ),
    "cattle_slaughterer": (
        "firm_qms_cattle_slaughterer_head",
        "firm_qms_cattle_slaughterer_rate",
    ),
    "calves_producer": (
        "firm_qms_calves_producer_head",
        "firm_qms_calves_producer_rate",
    ),
    "calves_slaughterer": (
        "firm_qms_calves_slaughterer_head",
        "firm_qms_calves_slaughterer_rate",
    ),
    "sheep_producer": ("firm_qms_sheep_producer_head", "firm_qms_sheep_producer_rate"),
    "sheep_slaughterer": (
        "firm_qms_sheep_slaughterer_head",
        "firm_qms_sheep_slaughterer_rate",
    ),
    "pigs_producer": ("firm_qms_pigs_producer_head", "firm_qms_pigs_producer_rate"),
    "pigs_slaughterer": (
        "firm_qms_pigs_slaughterer_head",
        "firm_qms_pigs_slaughterer_rate",
    ),
}


class firm_qms_levy(Variable):
    value_type = float
    entity = Firm
    label = "Quality Meat Scotland levy"
    documentation = (
        "Quality Meat Scotland levy the firm bears in Scotland (Quality Meat "
        "Scotland Order 2008 (SSI 2008/77)): for each component, the "
        "firm-supplied quantity (per head) times the firm-supplied rate, capped "
        "at the maximum in Sch 3 paras 7 and 8. The rate is set by Quality Meat "
        "Scotland and approved annually by the Scottish Ministers (Quality Meat "
        "Scotland Order 2008, SSI 2008/77, art 6(4)), so it is supplied by the "
        "firm; not a computed rule. Legal maxima: cattle producer £9.00; cattle "
        "slaughterer or exporter £3.00; calves producer £0.50; calves "
        "slaughterer or exporter £0.50; sheep producer £1.50; sheep slaughterer "
        "or exporter £0.50; pigs producer £2.40; pigs slaughterer or exporter "
        "£0.60. QMS's published rates for 1 April 2026 to 31 March 2027 "
        "(https://qmscotland.co.uk/about-qms/levy-rates): cattle producer "
        "£4.82; cattle slaughterer or exporter £1.50; calves producer £0.07; "
        "calves slaughterer or exporter £0.08; sheep producer £0.69; sheep "
        "slaughterer or exporter £0.23; pigs producer £1.17; pigs slaughterer "
        "or exporter £0.28. Incidence: the slaughterer or exporter pays both "
        "parts to QMS and deducts the producer levy from the price (Sch 3 para "
        "4); supply the producer quantity only for animals the firm produced, "
        "so a slaughterhouse does not count the producer levy it passes on. Not "
        "modelled: exemptions, reductions for administrative costs, "
        "late-payment rates and the levy's redistribution between nations."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2008/77/article/6",
        "https://www.legislation.gov.uk/ssi/2008/77/schedule/3/paragraph/7",
        "https://www.legislation.gov.uk/ssi/2008/77/schedule/3/paragraph/8",
        "https://qmscotland.co.uk/about-qms/levy-rates",
    )

    def formula(firm, period, parameters):
        maximum = parameters(
            period
        ).gov.scottish_government.quality_meat_scotland.maximum_rate
        total = 0
        for component, (quantity, rate) in COMPONENTS.items():
            capped_rate = min_(max_(firm(rate, period), 0), maximum[component])
            total = total + max_(firm(quantity, period), 0) * capped_rate
        return total
