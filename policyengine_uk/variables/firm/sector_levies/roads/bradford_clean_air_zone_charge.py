from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# (firm count input, charge parameter under gov.local_authorities.road_charges.clean_air_zones.bradford)
CHARGES = (
    ("firm_bradford_caz_heavy_vehicle_days", "heavy"),
    ("firm_bradford_caz_light_vehicle_days", "light"),
    ("firm_bradford_caz_taxi_vehicle_days", "taxi"),
)


class firm_bradford_clean_air_zone_charge(Variable):
    value_type = float
    entity = Firm
    label = "Bradford Clean Air Zone charge"
    documentation = (
        "Bradford Clean Air Zone charge paid by a firm per non-compliant "
        "vehicle per day, set by City of Bradford Metropolitan District Council "
        "under its charging scheme order (Transport Act 2000 Part 3; England), "
        "charged from 26 September 2022: heavy goods vehicles, buses and "
        "coaches (£50); light goods vehicles and minibuses (£9); hackney "
        "carriages and private hire vehicles (£7). Private cars are not "
        "charged. Sunset periods are not modelled. Exemptions, discounts and "
        "penalty charge notices are not modelled beyond what the inputs "
        "capture: supply the counts that pay the full charge. Each model year "
        "reads the charge in force on 30 April and applies it to the whole "
        "year; a change during the year is not apportioned. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.bradford.gov.uk/clean-air-zone/payments-and-charges/list-of-daily-charges",
        "https://www.gov.uk/guidance/driving-in-a-clean-air-zone",
    )

    def formula(firm, period, parameters):
        p = parameters(
            period
        ).gov.local_authorities.road_charges.clean_air_zones.bradford
        total = 0
        for count, charge in CHARGES:
            rate = p
            for key in charge.split("."):
                rate = rate[key]
            total = total + max_(firm(count, period), 0) * rate
        return total


class firm_bradford_caz_heavy_vehicle_days(Variable):
    value_type = float
    entity = Firm
    label = "Bradford Clean Air Zone chargeable days, heavy goods vehicles, buses and coaches"
    documentation = (
        "Days on which a firm vehicle in this class that does not meet the "
        "Bradford Clean Air Zone emission standards (and is not exempt) is "
        "driven in the zone, one per vehicle per day: heavy goods vehicles, "
        "buses and coaches. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_bradford_caz_light_vehicle_days(Variable):
    value_type = float
    entity = Firm
    label = (
        "Bradford Clean Air Zone chargeable days, light goods vehicles and minibuses"
    )
    documentation = (
        "Days on which a firm vehicle in this class that does not meet the "
        "Bradford Clean Air Zone emission standards (and is not exempt) is "
        "driven in the zone, one per vehicle per day: light goods vehicles and "
        "minibuses. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_bradford_caz_taxi_vehicle_days(Variable):
    value_type = float
    entity = Firm
    label = "Bradford Clean Air Zone chargeable days, hackney carriages and private hire vehicles"
    documentation = (
        "Days on which a firm vehicle in this class that does not meet the "
        "Bradford Clean Air Zone emission standards (and is not exempt) is "
        "driven in the zone, one per vehicle per day: hackney carriages and "
        "private hire vehicles. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
