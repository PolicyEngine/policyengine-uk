from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# (firm count input, charge parameter under gov.local_authorities.road_charges.clean_air_zones.bristol)
CHARGES = (
    ("firm_bristol_caz_heavy_vehicle_days", "heavy"),
    ("firm_bristol_caz_light_vehicle_days", "light"),
    ("firm_bristol_caz_taxi_vehicle_days", "taxi"),
)


class firm_bristol_clean_air_zone_charge(Variable):
    value_type = float
    entity = Firm
    label = "Bristol Clean Air Zone charge"
    documentation = (
        "Bristol Clean Air Zone charge paid by a firm per non-compliant vehicle "
        "per day, set by Bristol City Council under its charging scheme order "
        "(Transport Act 2000 Part 3; England), charged from 28 November 2022: "
        "heavy goods vehicles, buses and coaches (£100); cars and light goods "
        "vehicles under 3.5 tonnes (£9); taxis (£9). Cars are charged. Sunset "
        "periods are not modelled. Exemptions, discounts and penalty charge "
        "notices are not modelled beyond what the inputs capture: supply the "
        "counts that pay the full charge. Each model year reads the charge in "
        "force on 30 April and applies it to the whole year; a change during "
        "the year is not apportioned. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://bristol.gov.uk/streets-travel/bristol-caz/charges-and-checker",
        "https://www.gov.uk/guidance/driving-in-a-clean-air-zone",
    )

    def formula(firm, period, parameters):
        p = parameters(
            period
        ).gov.local_authorities.road_charges.clean_air_zones.bristol
        total = 0
        for count, charge in CHARGES:
            rate = p
            for key in charge.split("."):
                rate = rate[key]
            total = total + max_(firm(count, period), 0) * rate
        return total


class firm_bristol_caz_heavy_vehicle_days(Variable):
    value_type = float
    entity = Firm
    label = "Bristol Clean Air Zone chargeable days, heavy goods vehicles, buses and coaches"
    documentation = (
        "Days on which a firm vehicle in this class that does not meet the "
        "Bristol Clean Air Zone emission standards (and is not exempt) is "
        "driven in the zone, one per vehicle per day: heavy goods vehicles, "
        "buses and coaches. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_bristol_caz_light_vehicle_days(Variable):
    value_type = float
    entity = Firm
    label = "Bristol Clean Air Zone chargeable days, cars and light goods vehicles under 3.5 tonnes"
    documentation = (
        "Days on which a firm vehicle in this class that does not meet the "
        "Bristol Clean Air Zone emission standards (and is not exempt) is "
        "driven in the zone, one per vehicle per day: cars and light goods "
        "vehicles under 3.5 tonnes. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_bristol_caz_taxi_vehicle_days(Variable):
    value_type = float
    entity = Firm
    label = "Bristol Clean Air Zone chargeable days, taxis"
    documentation = (
        "Days on which a firm vehicle in this class that does not meet the "
        "Bristol Clean Air Zone emission standards (and is not exempt) is "
        "driven in the zone, one per vehicle per day: taxis. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
