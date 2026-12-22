from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# component: quantity input
QUANTITIES = {
    "milk": "firm_ahdb_milk_litres",
}


class firm_ahdb_milk_levy(Variable):
    value_type = float
    entity = Firm
    label = "AHDB levy: milk"
    documentation = (
        "AHDB levy: milk the firm bears in Great Britain (Agriculture and "
        "Horticulture Development Board Order 2008 (SI 2008/576)): for each "
        "component, the firm-supplied quantity (per litre) times the rate AHDB "
        "publishes, capped at the legal maximum in Sch 3 para 21(3). The rate "
        "is set by the Agriculture and Horticulture Development Board and "
        "approved by the appropriate authority (Agriculture and Horticulture "
        "Development Board Order 2008, SI 2008/576, art 6(4)); it is coded from "
        "the body's own page. AHDB's rates from 1 April 2024 "
        "(https://ahdb.org.uk/levy-increase-april-2024) and its 2025/26 rates "
        "from 1 April 2025, unchanged (AHDB levy rates for 2025/26, linked from "
        "https://ahdb.org.uk/levy-information); carried forward, no 2026/27 "
        "schedule found. Before April 2024 the page's previous rates apply, "
        "back-filled from 1 April 2008 (their start date was not read; Fable "
        "ruling, council and board rates). Rates: milk 0.08p. Legal maxima: "
        "milk 0.08p. The last published rate is carried forward flat (carried "
        "forward, not a forecast). Who pays: the buyer of milk from a producer, "
        "or a direct seller (Sch 3 para 21(1)); AHDB calls it the dairy "
        "farmer's levy, but no deduction from the price was read in the Order; "
        "this variable counts it for the firm that supplies the litres. Not "
        "modelled: exemptions, reductions for administrative costs, "
        "late-payment rates and the levy's redistribution between nations."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2008/576/article/6",
        "https://www.legislation.gov.uk/uksi/2008/576/schedule/3/part/5",
        "https://ahdb.org.uk/levy-increase-april-2024",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.defra.ahdb.rate.milk
        maximum = parameters(period).gov.defra.ahdb.maximum_rate.milk
        total = 0
        for component, quantity in QUANTITIES.items():
            capped_rate = min_(rate[component], maximum[component])
            total = total + max_(firm(quantity, period), 0) * capped_rate
        return total
