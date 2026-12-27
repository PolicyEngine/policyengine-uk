from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# (firm count input, charge parameter under gov.dft.dart_charge.charge)
CHARGES = (
    ("firm_dart_charge_car_crossings", "car"),
    ("firm_dart_charge_two_axle_crossings", "two_axle"),
    ("firm_dart_charge_multi_axle_crossings", "multi_axle"),
)


class firm_dart_charge(Variable):
    value_type = float
    entity = Firm
    label = "Dart Charge"
    documentation = (
        "Dartford-Thurrock River Crossing charge (Dart Charge) paid by a firm "
        "per crossing between 06:00 and 22:00 (A282 Trunk Road (Dartford- "
        "Thurrock Crossing Charging Scheme) Order 2013, SI 2013/2249, Sch 2 as "
        "varied by SI 2025/853; England): £3.50 for class B, £4.20 for class C "
        "and £8.40 for class D from 1 September 2025 (£2.50, £3.00 and £6.00 "
        "before). Motorcycles are free. Not modelled: the lower pre-pay account "
        "charges (£2.80, £3.60, £7.20), the local residents' discount scheme "
        "and exemptions. Exemptions, discounts and penalty charge notices are "
        "not modelled beyond what the inputs capture: supply the counts that "
        "pay the full charge. Each model year reads the charge in force on 30 "
        "April and applies it to the whole year; a change during the year is "
        "not apportioned. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2025/853/made",
        "https://www.gov.uk/pay-dartford-crossing-charge/charges",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.dft.dart_charge.charge
        total = 0
        for count, charge in CHARGES:
            rate = p
            for key in charge.split("."):
                rate = rate[key]
            total = total + max_(firm(count, period), 0) * rate
        return total


class firm_dart_charge_car_crossings(Variable):
    value_type = float
    entity = Firm
    label = "Dartford Crossing chargeable crossings, class B"
    documentation = (
        "Crossings of the Dartford-Thurrock crossing between 06:00 and 22:00 by "
        "firm vehicles in class B (cars, motorhomes and minibuses with 9 or "
        "fewer seats). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_dart_charge_two_axle_crossings(Variable):
    value_type = float
    entity = Firm
    label = "Dartford Crossing chargeable crossings, class C"
    documentation = (
        "Crossings of the Dartford-Thurrock crossing between 06:00 and 22:00 by "
        "firm vehicles in class C (buses, coaches, vans and goods vehicles with "
        "2 axles). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_dart_charge_multi_axle_crossings(Variable):
    value_type = float
    entity = Firm
    label = "Dartford Crossing chargeable crossings, class D"
    documentation = (
        "Crossings of the Dartford-Thurrock crossing between 06:00 and 22:00 by "
        "firm vehicles in class D (buses, coaches, vans and goods vehicles with "
        "more than 2 axles). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
