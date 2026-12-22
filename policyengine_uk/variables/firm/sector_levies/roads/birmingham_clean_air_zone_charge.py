from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# (firm count input, charge parameter under gov.local_authorities.road_charges.clean_air_zones.birmingham)
CHARGES = (
    ("firm_birmingham_caz_heavy_vehicle_days", "heavy"),
    ("firm_birmingham_caz_light_vehicle_days", "light"),
    ("firm_birmingham_caz_taxi_vehicle_days", "taxi"),
)


class firm_birmingham_clean_air_zone_charge(Variable):
    value_type = float
    entity = Firm
    label = "Birmingham Clean Air Zone charge"
    documentation = (
        "Birmingham Clean Air Zone charge paid by a firm per non-compliant "
        "vehicle per day, set by Birmingham City Council under its charging "
        "scheme order (Transport Act 2000 Part 3; England), charged from 14 "
        "June 2021: coaches, buses and heavy goods vehicles (£50); cars and "
        "light goods vehicles (£8); taxis and private hire vehicles (£8). Cars "
        "are charged. Sunset periods are not modelled. Exemptions, discounts "
        "and penalty charge notices are not modelled beyond what the inputs "
        "capture: supply the counts that pay the full charge. Each model year "
        "reads the charge in force on 30 April and applies it to the whole "
        "year; a change during the year is not apportioned. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.brumbreathes.co.uk/info/32/charges-operation/34/paying-drive-clean-air-zone",
        "https://www.gov.uk/guidance/driving-in-a-clean-air-zone",
    )

    def formula(firm, period, parameters):
        p = parameters(
            period
        ).gov.local_authorities.road_charges.clean_air_zones.birmingham
        total = 0
        for count, charge in CHARGES:
            rate = p
            for key in charge.split("."):
                rate = rate[key]
            total = total + max_(firm(count, period), 0) * rate
        return total


class firm_birmingham_caz_heavy_vehicle_days(Variable):
    value_type = float
    entity = Firm
    label = "Birmingham Clean Air Zone chargeable days, coaches, buses and heavy goods vehicles"
    documentation = (
        "Days on which a firm vehicle in this class that does not meet the "
        "Birmingham Clean Air Zone emission standards (and is not exempt) is "
        "driven in the zone, one per vehicle per day: coaches, buses and heavy "
        "goods vehicles. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_birmingham_caz_light_vehicle_days(Variable):
    value_type = float
    entity = Firm
    label = "Birmingham Clean Air Zone chargeable days, cars and light goods vehicles"
    documentation = (
        "Days on which a firm vehicle in this class that does not meet the "
        "Birmingham Clean Air Zone emission standards (and is not exempt) is "
        "driven in the zone, one per vehicle per day: cars and light goods "
        "vehicles. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_birmingham_caz_taxi_vehicle_days(Variable):
    value_type = float
    entity = Firm
    label = "Birmingham Clean Air Zone chargeable days, taxis and private hire vehicles"
    documentation = (
        "Days on which a firm vehicle in this class that does not meet the "
        "Birmingham Clean Air Zone emission standards (and is not exempt) is "
        "driven in the zone, one per vehicle per day: taxis and private hire "
        "vehicles. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
