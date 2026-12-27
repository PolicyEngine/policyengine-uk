from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# (firm count input, charge parameter under gov.local_authorities.road_charges.london.ulez)
CHARGES = (("firm_ulez_chargeable_days", "daily_charge"),)


class firm_ulez_charge(Variable):
    value_type = float
    entity = Firm
    label = "London ULEZ charge"
    documentation = (
        "Ultra Low Emission Zone charge paid by a firm for its cars, "
        "motorcycles, vans and specialist vehicles up to 3.5 tonnes, and "
        "minibuses up to 5 tonnes, that do not meet the ULEZ emission standards "
        "and are driven in Greater London (24 hours, every day except Christmas "
        "Day): £12.50 per vehicle per day (London). Heavier vehicles pay the "
        "LEZ instead. Exemptions, discounts and penalty charge notices are not "
        "modelled beyond what the inputs capture: supply the counts that pay "
        "the full charge. Each model year reads the charge in force on 30 April "
        "and applies it to the whole year; a change during the year is not "
        "apportioned. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://tfl.gov.uk/modes/driving/ultra-low-emission-zone",)

    def formula(firm, period, parameters):
        p = parameters(period).gov.local_authorities.road_charges.london.ulez
        total = 0
        for count, charge in CHARGES:
            rate = p
            for key in charge.split("."):
                rate = rate[key]
            total = total + max_(firm(count, period), 0) * rate
        return total


class firm_ulez_chargeable_days(Variable):
    value_type = float
    entity = Firm
    label = "ULEZ chargeable vehicle days"
    documentation = (
        "Days on which a firm vehicle that does not meet the ULEZ standards "
        "(and is not exempt) is driven in the zone, one per vehicle per day. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
