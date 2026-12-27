from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_bsog_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Bus Service Operators Grant received by the firm"
    documentation = (
        "Bus Service Operators Grant (BSOG) for commercial local bus services "
        "in England, which DfT pays from Exchequer funds under the Transport "
        "Act 2000 s. 154. Formula, under gov.dft.bsog: the fuel grant, "
        "litres of diesel or biofuel (firm_bsog_diesel_litres) times 34.57p, "
        "plus litres of petrol (firm_bsog_petrol_litres) times 32.66p, plus "
        "kilograms of road fuel gas (firm_bsog_gas_kg) times 18.88p, raised "
        "by 8% times the share of fuel used by smartcard-fitted vehicles "
        "(firm_bsog_smartcard_share) and by a further 2% times the share "
        "used by vehicles with automatic vehicle location "
        "(firm_bsog_avl_share); the page does not say whether the 2% adds "
        "to or multiplies the 8%, and the rule adds them. On top, 6p per km "
        "run by certified low carbon emission buses "
        "(firm_bsog_low_carbon_bus_km) and 22p per km run by zero emission "
        "buses (firm_bsog_zero_emission_bus_km), which get no fuel rate or "
        "other incentive. The fuel rates date from 1 January 2014 and the "
        "incentive rates are verified from 2025-26; none has an end date, "
        "so they are carried forward, not a forecast. Not modelled: "
        "eligibility of services (enter fuel for eligible commercial "
        "services only). BSOG+ is a separate grant (firm_bsog_plus_receipt). "
        "This rule takes 7 inputs, one more than the six-input guide. It is "
        "built because each fuel and distance input is multiplied by its "
        "own published rate, and nothing is looked up in a table. The 8% "
        "smartcard and 2% vehicle location uplifts are added, not "
        "multiplied; the guidance does not say which. Negative inputs "
        "count as 0 and shares are limited to 0 to 1. The receipt is not "
        "netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.uk/government/publications/bus-service-operators-grant-guidance-for-commercial-transport-operators/bus-service-operators-grant-guidance-for-commercial-transport-operators",
        "https://www.legislation.gov.uk/ukpga/2000/38/section/154",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.dft.bsog
        diesel = max_(firm("firm_bsog_diesel_litres", period), 0)
        petrol = max_(firm("firm_bsog_petrol_litres", period), 0)
        gas = max_(firm("firm_bsog_gas_kg", period), 0)
        smartcard = clip(firm("firm_bsog_smartcard_share", period), 0, 1)
        avl = clip(firm("firm_bsog_avl_share", period), 0, 1)
        low_carbon_km = max_(firm("firm_bsog_low_carbon_bus_km", period), 0)
        zero_emission_km = max_(firm("firm_bsog_zero_emission_bus_km", period), 0)
        fuel = (
            diesel * p.rate_per_litre_diesel
            + petrol * p.rate_per_litre_petrol
            + gas * p.rate_per_kg_gas
        )
        uplift = 1 + p.smartcard_uplift * smartcard + p.avl_uplift * avl
        return (
            fuel * uplift
            + low_carbon_km * p.low_carbon_bus_rate_per_km
            + zero_emission_km * p.zero_emission_bus_rate_per_km
        )
