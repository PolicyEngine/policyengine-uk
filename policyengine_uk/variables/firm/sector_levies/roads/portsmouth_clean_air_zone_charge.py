from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# (firm count input, charge parameter under gov.local_authorities.road_charges.clean_air_zones.portsmouth)
CHARGES = (
    ("firm_portsmouth_caz_heavy_vehicle_days", "heavy"),
    ("firm_portsmouth_caz_taxi_vehicle_days", "taxi"),
)


class firm_portsmouth_clean_air_zone_charge(Variable):
    value_type = float
    entity = Firm
    label = "Portsmouth Clean Air Zone charge"
    documentation = (
        "Portsmouth Clean Air Zone charge paid by a firm per non-compliant "
        "vehicle per day, set by Portsmouth City Council under its charging "
        "scheme order (Transport Act 2000 Part 3; England), charged from 29 "
        "November 2021: heavy goods vehicles, buses and coaches (£50); taxis "
        "and private hire vehicles (£10). Cars and vans are not charged. Sunset "
        "periods are not modelled. Exemptions, discounts and penalty charge "
        "notices are not modelled beyond what the inputs capture: supply the "
        "counts that pay the full charge. Each model year reads the charge in "
        "force on 30 April and applies it to the whole year; a change during "
        "the year is not apportioned. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://cleanerairportsmouth.co.uk/clean-air-zone/",
        "https://www.gov.uk/guidance/driving-in-a-clean-air-zone",
    )

    def formula(firm, period, parameters):
        p = parameters(
            period
        ).gov.local_authorities.road_charges.clean_air_zones.portsmouth
        total = 0
        for count, charge in CHARGES:
            rate = p
            for key in charge.split("."):
                rate = rate[key]
            total = total + max_(firm(count, period), 0) * rate
        return total


class firm_portsmouth_caz_heavy_vehicle_days(Variable):
    value_type = float
    entity = Firm
    label = "Portsmouth Clean Air Zone chargeable days, heavy goods vehicles, buses and coaches"
    documentation = (
        "Days on which a firm vehicle in this class that does not meet the "
        "Portsmouth Clean Air Zone emission standards (and is not exempt) is "
        "driven in the zone, one per vehicle per day: heavy goods vehicles, "
        "buses and coaches. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_portsmouth_caz_taxi_vehicle_days(Variable):
    value_type = float
    entity = Firm
    label = "Portsmouth Clean Air Zone chargeable days, taxis and private hire vehicles"
    documentation = (
        "Days on which a firm vehicle in this class that does not meet the "
        "Portsmouth Clean Air Zone emission standards (and is not exempt) is "
        "driven in the zone, one per vehicle per day: taxis and private hire "
        "vehicles. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
