from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# (firm count input, charge parameter under gov.local_authorities.road_charges.durham)
CHARGES = (("firm_durham_road_user_charge_days", "daily_charge"),)


class firm_durham_road_user_charge(Variable):
    value_type = float
    entity = Firm
    label = "Durham road user charge"
    documentation = (
        "Durham City road user charge paid by a firm for its vehicles using the "
        "Durham peninsula zone between 10:00 and 02:00 (not Christmas Day, "
        "Boxing Day or New Year's Day), set by Durham County Council (England): "
        "£5 per vehicle per day. Not modelled: exempt vehicles (taxis, buses, "
        "post and utility vehicles and others). Exemptions, discounts and "
        "penalty charge notices are not modelled beyond what the inputs "
        "capture: supply the counts that pay the full charge. Each model year "
        "reads the charge in force on 30 April and applies it to the whole "
        "year; a change during the year is not apportioned. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://www.durham.gov.uk/ruc",)

    def formula(firm, period, parameters):
        p = parameters(period).gov.local_authorities.road_charges.durham
        total = 0
        for count, charge in CHARGES:
            rate = p
            for key in charge.split("."):
                rate = rate[key]
            total = total + max_(firm(count, period), 0) * rate
        return total


class firm_durham_road_user_charge_days(Variable):
    value_type = float
    entity = Firm
    label = "Durham road user charge vehicle days"
    documentation = (
        "Days on which a firm vehicle that is not exempt uses the Durham City "
        "road user charge zone in charging hours, one per vehicle per day. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
