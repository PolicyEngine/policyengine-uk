from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# (firm count input, charge parameter under gov.local_authorities.road_charges.london.lez)
CHARGES = (
    ("firm_lez_heavy_euro_iv_days", "heavy_euro_iv"),
    ("firm_lez_heavy_pre_euro_iv_days", "heavy_pre_euro_iv"),
)


class firm_london_lez_charge(Variable):
    value_type = float
    entity = Firm
    label = "London LEZ charge"
    documentation = (
        "London Low Emission Zone charge paid by a firm for its lorries, heavy "
        "vans and specialist heavy vehicles over 3.5 tonnes and buses, "
        "minibuses and coaches over 5 tonnes that do not meet Euro VI (NOx and "
        "PM) and are driven in Greater London: £100 a day if they meet Euro IV "
        "(PM), £300 if not, from 1 March 2021 (London). Not modelled: the £100 "
        "charge for older large vans and minibuses that miss Euro 3, an amount "
        "whose start date was not read. Exemptions, discounts and penalty "
        "charge notices are not modelled beyond what the inputs capture: supply "
        "the counts that pay the full charge. Each model year reads the charge "
        "in force on 30 April and applies it to the whole year; a change during "
        "the year is not apportioned. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://tfl.gov.uk/modes/driving/low-emission-zone/make-a-payment",
        "https://www.london.gov.uk/press-releases/mayoral/new-tighter-lez-standards-for-hgvs-in-london",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.local_authorities.road_charges.london.lez
        total = 0
        for count, charge in CHARGES:
            rate = p
            for key in charge.split("."):
                rate = rate[key]
            total = total + max_(firm(count, period), 0) * rate
        return total


class firm_lez_heavy_euro_iv_days(Variable):
    value_type = float
    entity = Firm
    label = "LEZ vehicle days, heavy vehicles meeting Euro IV but not Euro VI"
    documentation = (
        "Days on which a firm heavy vehicle (over 3.5 tonnes, or a bus or coach "
        "over 5 tonnes) that meets Euro IV (PM) but not Euro VI (NOx and PM) is "
        "driven in the London LEZ. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_lez_heavy_pre_euro_iv_days(Variable):
    value_type = float
    entity = Firm
    label = "LEZ vehicle days, heavy vehicles not meeting Euro IV"
    documentation = (
        "Days on which a firm heavy vehicle (over 3.5 tonnes, or a bus or coach "
        "over 5 tonnes) that does not meet Euro IV (PM) is driven in the London "
        "LEZ. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
