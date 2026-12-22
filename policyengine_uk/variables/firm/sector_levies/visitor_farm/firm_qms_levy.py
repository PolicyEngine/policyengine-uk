from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# component: quantity input
QUANTITIES = {
    "cattle_producer": "firm_qms_cattle_producer_head",
    "cattle_slaughterer": "firm_qms_cattle_slaughterer_head",
    "calves_producer": "firm_qms_calves_producer_head",
    "calves_slaughterer": "firm_qms_calves_slaughterer_head",
    "sheep_producer": "firm_qms_sheep_producer_head",
    "sheep_slaughterer": "firm_qms_sheep_slaughterer_head",
    "pigs_producer": "firm_qms_pigs_producer_head",
    "pigs_slaughterer": "firm_qms_pigs_slaughterer_head",
}


class firm_qms_levy(Variable):
    value_type = float
    entity = Firm
    label = "Quality Meat Scotland levy"
    documentation = (
        "Quality Meat Scotland levy the firm bears in Scotland (Quality Meat "
        "Scotland Order 2008 (SSI 2008/77)): for each component, the "
        "firm-supplied quantity (per head) times the rate Quality Meat Scotland "
        "publishes, capped at the legal maximum in Sch 3 paras 7 and 8. The "
        "rate is set by Quality Meat Scotland and approved annually by the "
        "Scottish Ministers (Quality Meat Scotland Order 2008, SSI 2008/77, art "
        "6(4)); it is coded from the body's own page. QMS's rates for 1 April "
        "2026 to 31 March 2027 (https://qmscotland.co.uk/about-qms/levy-rates); "
        "earlier rates were lower and were not read; back-filled with the first "
        "rate read (Fable ruling, council and board rates). Rates: cattle "
        "producer £4.82; cattle slaughterer or exporter £1.50; calves producer "
        "£0.07; calves slaughterer or exporter £0.08; sheep producer £0.69; "
        "sheep slaughterer or exporter £0.23; pigs producer £1.17; pigs "
        "slaughterer or exporter £0.28. Legal maxima: cattle producer £9.00; "
        "cattle slaughterer or exporter £3.00; calves producer £0.50; calves "
        "slaughterer or exporter £0.50; sheep producer £1.50; sheep slaughterer "
        "or exporter £0.50; pigs producer £2.40; pigs slaughterer or exporter "
        "£0.60, from 22 December 2023 (SSI 2023/378); before then cattle £5.25 "
        "and £1.75, sheep £0.60 and £0.20, pigs £1.075 and £0.275, calves "
        "unchanged. The back-filled sheep and pig rates exceed those earlier "
        "maxima, so before 2024 they are capped at them, the law's limit. The "
        "last published rate is carried forward flat (carried forward, not a "
        "forecast). Incidence: the slaughterer or exporter pays both parts to "
        "QMS and deducts the producer levy from the price (Sch 3 para 4); "
        "supply the producer quantity only for animals the firm produced, so a "
        "slaughterhouse does not count the producer levy it passes on. Not "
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
        rate = parameters(period).gov.scottish_government.quality_meat_scotland.rate
        maximum = parameters(
            period
        ).gov.scottish_government.quality_meat_scotland.maximum_rate
        total = 0
        for component, quantity in QUANTITIES.items():
            capped_rate = min_(rate[component], maximum[component])
            total = total + max_(firm(quantity, period), 0) * capped_rate
        return total
