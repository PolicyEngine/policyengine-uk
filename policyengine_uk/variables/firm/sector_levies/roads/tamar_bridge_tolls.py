from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# (firm count input, charge parameter under gov.local_authorities.road_charges.tamar_bridge)
CHARGES = (
    ("firm_tamar_bridge_car_or_van_crossings", "car_or_van"),
    ("firm_tamar_bridge_heavy_two_axles_crossings", "heavy_two_axles"),
    ("firm_tamar_bridge_heavy_three_axles_crossings", "heavy_three_axles"),
    (
        "firm_tamar_bridge_heavy_four_or_more_axles_crossings",
        "heavy_four_or_more_axles",
    ),
)


class firm_tamar_bridge_tolls(Variable):
    value_type = float
    entity = Firm
    label = "Tamar Bridge tolls"
    documentation = (
        "Tamar Bridge tolls paid by a firm per one-way crossing from Saltash to "
        "Plymouth, cash or card, as published by Tamar Crossings (England); the "
        "latest toll order listed is the Tamar Bridge and Torpoint Ferry "
        "(Revision of Tolls) Order 2025 (SI 2025/457), whose text was not read: "
        "£3.00 under 3.5 "
        "tonnes with 2 axles; over 3.5 tonnes £7.30 with 2 axles, £12.00 with 3 "
        "and £16.50 with 4 or more. Motorcycles cross free. Not modelled: the "
        "TamarTag half-price toll, trailers (which double the toll) and the "
        "Torpoint Ferry tolls. Exemptions, discounts and penalty charge notices "
        "are not modelled beyond what the inputs capture: supply the counts "
        "that pay the full charge. Each model year reads the charge in force on "
        "30 April and applies it to the whole year; a change during the year is "
        "not apportioned. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.tamarcrossings.org.uk/",
        "https://www.legislation.gov.uk/all?title=Tamar%20Bridge",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.local_authorities.road_charges.tamar_bridge
        total = 0
        for count, charge in CHARGES:
            rate = p
            for key in charge.split("."):
                rate = rate[key]
            total = total + max_(firm(count, period), 0) * rate
        return total


class firm_tamar_bridge_car_or_van_crossings(Variable):
    value_type = float
    entity = Firm
    label = "Tamar Bridge tolled crossings, vehicles under 3.5 tonnes with 2 axles"
    documentation = (
        "One-way crossings of the Tamar Bridge from Saltash to Plymouth by firm "
        "vehicles under 3.5 tonnes with 2 axles, without a trailer. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_tamar_bridge_heavy_two_axles_crossings(Variable):
    value_type = float
    entity = Firm
    label = "Tamar Bridge tolled crossings, vehicles over 3.5 tonnes with 2 axles"
    documentation = (
        "One-way crossings of the Tamar Bridge from Saltash to Plymouth by firm "
        "vehicles over 3.5 tonnes with 2 axles, without a trailer. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_tamar_bridge_heavy_three_axles_crossings(Variable):
    value_type = float
    entity = Firm
    label = "Tamar Bridge tolled crossings, vehicles over 3.5 tonnes with 3 axles"
    documentation = (
        "One-way crossings of the Tamar Bridge from Saltash to Plymouth by firm "
        "vehicles over 3.5 tonnes with 3 axles, without a trailer. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_tamar_bridge_heavy_four_or_more_axles_crossings(Variable):
    value_type = float
    entity = Firm
    label = (
        "Tamar Bridge tolled crossings, vehicles over 3.5 tonnes with 4 or more axles"
    )
    documentation = (
        "One-way crossings of the Tamar Bridge from Saltash to Plymouth by firm "
        "vehicles over 3.5 tonnes with 4 or more axles, without a trailer. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
