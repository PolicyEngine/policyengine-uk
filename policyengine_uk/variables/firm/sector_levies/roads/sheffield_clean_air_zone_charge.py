from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# (firm count input, charge parameter under gov.local_authorities.road_charges.clean_air_zones.sheffield)
CHARGES = (
    ("firm_sheffield_caz_heavy_vehicle_days", "heavy"),
    ("firm_sheffield_caz_light_vehicle_days", "light"),
    ("firm_sheffield_caz_taxi_vehicle_days", "taxi"),
)


class firm_sheffield_clean_air_zone_charge(Variable):
    value_type = float
    entity = Firm
    label = "Sheffield Clean Air Zone charge"
    documentation = (
        "Sheffield Clean Air Zone charge paid by a firm per non-compliant "
        "vehicle per day, set by Sheffield City Council under its charging "
        "scheme order (Transport Act 2000 Part 3; England), charged from 27 "
        "February 2023: buses, coaches and heavy goods vehicles (£50); light "
        "goods vehicles and vans (£10); taxis (£10). Private cars are not "
        "charged. Sunset periods are not modelled. Exemptions, discounts and "
        "penalty charge notices are not modelled beyond what the inputs "
        "capture: supply the counts that pay the full charge. Each model year "
        "reads the charge in force on 30 April and applies it to the whole "
        "year; a change during the year is not apportioned. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.sheffield.gov.uk/clean-air-zone-sheffield/clean-air-zone-charges-and-how-pay",
        "https://www.gov.uk/guidance/driving-in-a-clean-air-zone",
    )

    def formula(firm, period, parameters):
        p = parameters(
            period
        ).gov.local_authorities.road_charges.clean_air_zones.sheffield
        total = 0
        for count, charge in CHARGES:
            rate = p
            for key in charge.split("."):
                rate = rate[key]
            total = total + max_(firm(count, period), 0) * rate
        return total


class firm_sheffield_caz_heavy_vehicle_days(Variable):
    value_type = float
    entity = Firm
    label = "Sheffield Clean Air Zone chargeable days, buses, coaches and heavy goods vehicles"
    documentation = (
        "Days on which a firm vehicle in this class that does not meet the "
        "Sheffield Clean Air Zone emission standards (and is not exempt) is "
        "driven in the zone, one per vehicle per day: buses, coaches and heavy "
        "goods vehicles. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_sheffield_caz_light_vehicle_days(Variable):
    value_type = float
    entity = Firm
    label = "Sheffield Clean Air Zone chargeable days, light goods vehicles and vans"
    documentation = (
        "Days on which a firm vehicle in this class that does not meet the "
        "Sheffield Clean Air Zone emission standards (and is not exempt) is "
        "driven in the zone, one per vehicle per day: light goods vehicles and "
        "vans. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_sheffield_caz_taxi_vehicle_days(Variable):
    value_type = float
    entity = Firm
    label = "Sheffield Clean Air Zone chargeable days, taxis"
    documentation = (
        "Days on which a firm vehicle in this class that does not meet the "
        "Sheffield Clean Air Zone emission standards (and is not exempt) is "
        "driven in the zone, one per vehicle per day: taxis. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
