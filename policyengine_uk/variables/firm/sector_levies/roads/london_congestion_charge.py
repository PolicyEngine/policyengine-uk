from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# (firm count input, charge parameter under gov.local_authorities.road_charges.london.congestion_charge)
CHARGES = (
    ("firm_congestion_charge_days", "daily_charge"),
    ("firm_congestion_charge_late_days", "late_payment_daily_charge"),
)


class firm_london_congestion_charge(Variable):
    value_type = float
    entity = Firm
    label = "London Congestion Charge"
    documentation = (
        "London Congestion Charge paid by a firm for its vehicles driven in the "
        "central zone in charging hours (07:00-18:00 weekdays, 12:00-18:00 at "
        "weekends and on bank holidays; none from Christmas Day to the New "
        "Year's Day bank holiday), payable by the registered keeper (Greater "
        "London (Central Zone) Congestion Charging Order 2004 as varied; "
        "London). The firm supplies its chargeable vehicle days paid on the day "
        "or in advance (£15, £18 from 2 January 2026) and those paid by the "
        "third day after travel (£17.50, £21 from 2 January 2026). Not "
        "modelled: the Cleaner Vehicle Discount for electric vehicles on Auto "
        "Pay (25% for cars, 50% for vans, HGVs and quadricycles from 2 January "
        "2026, halving from 4 March 2030), the residents' discount and the "
        "exemptions. Exemptions, discounts and penalty charge notices are not "
        "modelled beyond what the inputs capture: supply the counts that pay "
        "the full charge. Each model year reads the charge in force on 30 April "
        "and applies it to the whole year; a change during the year is not "
        "apportioned. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://tfl.gov.uk/modes/driving/congestion-charge",
        "https://www.london.gov.uk/md3442-changes-congestion-charging-scheme",
    )

    def formula(firm, period, parameters):
        p = parameters(
            period
        ).gov.local_authorities.road_charges.london.congestion_charge
        total = 0
        for count, charge in CHARGES:
            rate = p
            for key in charge.split("."):
                rate = rate[key]
            total = total + max_(firm(count, period), 0) * rate
        return total


class firm_congestion_charge_days(Variable):
    value_type = float
    entity = Firm
    label = "Congestion Charge vehicle days paid on the day or in advance"
    documentation = (
        "Vehicle charging days in the London Congestion Charge zone for which "
        "the firm pays the charge on the day of travel or in advance (one per "
        "vehicle per charging day; vehicles with a 100% exemption or discount "
        "excluded). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_congestion_charge_late_days(Variable):
    value_type = float
    entity = Firm
    label = "Congestion Charge vehicle days paid by the third day after travel"
    documentation = (
        "Vehicle charging days in the London Congestion Charge zone for which "
        "the firm pays the higher charge by midnight on the third charging day "
        "after travel. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
