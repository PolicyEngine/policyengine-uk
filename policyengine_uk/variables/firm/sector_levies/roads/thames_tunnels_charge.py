from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# (firm count input, charge parameter under gov.local_authorities.road_charges.london.thames_tunnels)
CHARGES = (
    ("firm_thames_tunnels_car_or_small_van_peak_crossings", "peak.car_or_small_van"),
    (
        "firm_thames_tunnels_car_or_small_van_off_peak_crossings",
        "off_peak.car_or_small_van",
    ),
    ("firm_thames_tunnels_large_van_peak_crossings", "peak.large_van"),
    ("firm_thames_tunnels_large_van_off_peak_crossings", "off_peak.large_van"),
    ("firm_thames_tunnels_hgv_peak_crossings", "peak.hgv"),
    ("firm_thames_tunnels_hgv_off_peak_crossings", "off_peak.hgv"),
)


class firm_blackwall_silvertown_tunnels_charge(Variable):
    value_type = float
    entity = Firm
    label = "Blackwall and Silvertown tunnels charge"
    documentation = (
        "Blackwall and Silvertown tunnels user charge paid by a firm, per "
        "crossing in either direction from 06:00 to 22:00 every day except "
        "Christmas Day, from 7 April 2025 (London). Peak and off-peak charges "
        "by vehicle class: cars and small vans £4.00 and £1.50, large vans "
        "£6.50 and £2.50, heavy goods vehicles £10.00 and £5.00 from 7 April "
        "2025; raised on 21 September 2026 and again on 1 March 2027. Not "
        "modelled: motorcycles, the £1 off-peak small business discount, the "
        "low income residents' discount and exemptions. Exemptions, discounts "
        "and penalty charge notices are not modelled beyond what the inputs "
        "capture: supply the counts that pay the full charge. Each model year "
        "reads the charge in force on 30 April and applies it to the whole "
        "year; a change during the year is not apportioned. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://tfl.gov.uk/modes/driving/silvertown-blackwall-tunnels-charge/paying-blackwall-and-silvertown-tunnel-charges",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.local_authorities.road_charges.london.thames_tunnels
        total = 0
        for count, charge in CHARGES:
            rate = p
            for key in charge.split("."):
                rate = rate[key]
            total = total + max_(firm(count, period), 0) * rate
        return total


class firm_thames_tunnels_car_or_small_van_peak_crossings(Variable):
    value_type = float
    entity = Firm
    label = "Blackwall and Silvertown tunnels peak-rate crossings, cars and small vans"
    documentation = (
        "Crossings of the Blackwall or Silvertown tunnel by firm cars and small "
        "vans charged at the peak rate: Auto Pay crossings 06:00-10:00 "
        "northbound and 16:00-19:00 southbound on weekdays, and every crossing "
        "paid by phone or online. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_thames_tunnels_car_or_small_van_off_peak_crossings(Variable):
    value_type = float
    entity = Firm
    label = "Blackwall and Silvertown tunnels off-peak crossings, cars and small vans"
    documentation = (
        "Crossings of the Blackwall or Silvertown tunnel by firm cars and small "
        "vans registered for Auto Pay at other charging times (06:00-22:00, "
        "including weekends). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_thames_tunnels_large_van_peak_crossings(Variable):
    value_type = float
    entity = Firm
    label = "Blackwall and Silvertown tunnels peak-rate crossings, large vans"
    documentation = (
        "Crossings of the Blackwall or Silvertown tunnel by firm large vans "
        "charged at the peak rate: Auto Pay crossings 06:00-10:00 northbound "
        "and 16:00-19:00 southbound on weekdays, and every crossing paid by "
        "phone or online. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_thames_tunnels_large_van_off_peak_crossings(Variable):
    value_type = float
    entity = Firm
    label = "Blackwall and Silvertown tunnels off-peak crossings, large vans"
    documentation = (
        "Crossings of the Blackwall or Silvertown tunnel by firm large vans "
        "registered for Auto Pay at other charging times (06:00-22:00, "
        "including weekends). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_thames_tunnels_hgv_peak_crossings(Variable):
    value_type = float
    entity = Firm
    label = "Blackwall and Silvertown tunnels peak-rate crossings, heavy goods vehicles"
    documentation = (
        "Crossings of the Blackwall or Silvertown tunnel by firm heavy goods "
        "vehicles charged at the peak rate: Auto Pay crossings 06:00-10:00 "
        "northbound and 16:00-19:00 southbound on weekdays, and every crossing "
        "paid by phone or online. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_thames_tunnels_hgv_off_peak_crossings(Variable):
    value_type = float
    entity = Firm
    label = "Blackwall and Silvertown tunnels off-peak crossings, heavy goods vehicles"
    documentation = (
        "Crossings of the Blackwall or Silvertown tunnel by firm heavy goods "
        "vehicles registered for Auto Pay at other charging times (06:00-22:00, "
        "including weekends). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
