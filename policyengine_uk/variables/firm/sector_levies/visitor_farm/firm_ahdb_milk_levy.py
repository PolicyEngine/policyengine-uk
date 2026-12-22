from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# component: (quantity input, firm-supplied rate input)
COMPONENTS = {
    "milk": ("firm_ahdb_milk_litres", "firm_ahdb_milk_rate"),
}


class firm_ahdb_milk_levy(Variable):
    value_type = float
    entity = Firm
    label = "AHDB levy: milk"
    documentation = (
        "AHDB levy: milk the firm bears in Great Britain (Agriculture and "
        "Horticulture Development Board Order 2008 (SI 2008/576)): for each "
        "component, the firm-supplied quantity (per litre) times the "
        "firm-supplied rate, capped at the maximum in Sch 3 para 21(3). The "
        "rate is set by the Agriculture and Horticulture Development Board and "
        "approved by the appropriate authority (Agriculture and Horticulture "
        "Development Board Order 2008, SI 2008/576, art 6(4)), so it is "
        "supplied by the firm; not a computed rule. Legal maxima: milk 0.08p. "
        "AHDB's published rate from 1 April 2024 (later rates are only in a "
        "PDF, not read) (https://ahdb.org.uk/levy-increase-april-2024): milk "
        "0.08p. Who pays: the buyer of milk from a producer, or a direct seller "
        "(Sch 3 para 21(1)); AHDB calls it the dairy farmer's levy, but no "
        "deduction from the price was read in the Order; this variable counts "
        "it for the firm that supplies the litres. Not modelled: exemptions, "
        "reductions for administrative costs, late-payment rates and the levy's "
        "redistribution between nations."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2008/576/article/6",
        "https://www.legislation.gov.uk/uksi/2008/576/schedule/3/part/5",
        "https://ahdb.org.uk/levy-increase-april-2024",
    )

    def formula(firm, period, parameters):
        maximum = parameters(period).gov.defra.ahdb.maximum_rate.milk
        total = 0
        for component, (quantity, rate) in COMPONENTS.items():
            capped_rate = min_(max_(firm(rate, period), 0), maximum[component])
            total = total + max_(firm(quantity, period), 0) * capped_rate
        return total
