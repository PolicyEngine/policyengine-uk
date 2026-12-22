from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_bsog_plus_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Bus Service Operators Grant Plus received by the firm"
    documentation = (
        "Bus Service Operators Grant Plus (BSOG+), a discretionary DfT grant "
        "paid from Exchequer funds on top of BSOG for commercial bus "
        "services in England. Formula, for a participating firm "
        "(firm_bsog_plus_participant), under gov.dft.bsog_plus: litres of "
        "diesel or biofuel (firm_bsog_diesel_litres) times 9.14p, plus "
        "kilograms of road fuel gas (firm_bsog_gas_kg) times 4.99p, plus km "
        "run by zero emission buses (firm_bsog_zero_emission_bus_km) times "
        "6.75p, plus all eligible km (firm_bsog_plus_km) times 3.21p. "
        "Rates apply from April 2024; the scheme runs until 31 March 2027, "
        "so the rule gives 0 from 2027-28, and 0 before 2024-25, whose "
        "higher rates are not on the page. Not modelled: eligibility of "
        "services, and the conflict between the pages on the end date (the "
        "terms and conditions say 31 March 2026; the later-updated page "
        "says 31 March 2027 and is used). Negative inputs count as 0. The "
        "receipt is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.gov.uk/government/publications/bus-service-operators-grant-plus/how-the-bus-service-operators-grant-plus-bsog-works"

    def formula(firm, period, parameters):
        p = parameters(period).gov.dft.bsog_plus
        participant = firm("firm_bsog_plus_participant", period)
        diesel = max_(firm("firm_bsog_diesel_litres", period), 0)
        gas = max_(firm("firm_bsog_gas_kg", period), 0)
        zero_emission_km = max_(firm("firm_bsog_zero_emission_bus_km", period), 0)
        km = max_(firm("firm_bsog_plus_km", period), 0)
        grant = (
            diesel * p.rate_per_litre_diesel
            + gas * p.rate_per_kg_gas
            + zero_emission_km * p.zero_emission_bus_rate_per_km
            + km * p.distance_rate_per_km
        )
        return where(participant, grant, 0)
