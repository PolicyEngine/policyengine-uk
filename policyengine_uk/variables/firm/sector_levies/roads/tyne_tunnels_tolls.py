from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# (firm count input, charge parameter under gov.local_authorities.road_charges.tyne_tunnels)
CHARGES = (
    ("firm_tyne_tunnels_light_crossings", "light"),
    ("firm_tyne_tunnels_heavy_crossings", "heavy"),
)


class firm_tyne_tunnels_tolls(Variable):
    value_type = float
    entity = Firm
    label = "Tyne Tunnels tolls"
    documentation = (
        "Tyne Tunnels tolls paid by a firm per passage, at the maximum tolls "
        "set by order for the North East Combined Authority (River Tyne "
        "(Tunnels) Order 2005; England): £2.50 for a vehicle up to 3.5 tonnes "
        "and £5.00 over, from 1 May 2025 (SI 2025/449); £2.60 and £5.20 from 1 "
        "May 2026 (SI 2026/403). Motorcycles pay nothing. Not modelled: the 10% "
        "pre-paid account discount. Exemptions, discounts and penalty charge "
        "notices are not modelled beyond what the inputs capture: supply the "
        "counts that pay the full charge. Each model year reads the charge in "
        "force on 30 April and applies it to the whole year; a change during "
        "the year is not apportioned. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2026/403/made",
        "https://www.legislation.gov.uk/uksi/2025/449/made",
        "https://www.tt2.co.uk/toll-charges/",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.local_authorities.road_charges.tyne_tunnels
        total = 0
        for count, charge in CHARGES:
            rate = p
            for key in charge.split("."):
                rate = rate[key]
            total = total + max_(firm(count, period), 0) * rate
        return total


class firm_tyne_tunnels_light_crossings(Variable):
    value_type = float
    entity = Firm
    label = "Tyne Tunnels passages, vehicles up to 3.5 tonnes"
    documentation = (
        "Passages through the Tyne Tunnels by firm vehicles (other than "
        "motorcycles) with a maximum weight not exceeding 3.5 tonnes (class 2). "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_tyne_tunnels_heavy_crossings(Variable):
    value_type = float
    entity = Firm
    label = "Tyne Tunnels passages, vehicles over 3.5 tonnes"
    documentation = (
        "Passages through the Tyne Tunnels by firm vehicles over 3.5 tonnes "
        "(class 3). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
