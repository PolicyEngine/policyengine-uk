from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.energy_levies import electricity_mwh, in_northern_ireland


class firm_ni_public_service_obligation_borne(Variable):
    value_type = float
    entity = Firm
    label = "Northern Ireland public service obligation charge borne by the firm"
    documentation = (
        "The Northern Ireland electricity public service obligation charge in "
        "the price of the electricity the firm buys: its megawatt hours "
        "(firm_electricity_kwh) times "
        "gov.uregni.public_service_obligation.rate. Northern Ireland only: 0 "
        "elsewhere. The rate can be negative, a refund, and is not floored, "
        "so this can be negative, as in 2025-26 and 2026-27. Modelled from "
        "2025-26: 2024-25 has a half-year whose rate was not read, so the 0 "
        "there and earlier is a gap, not a zero charge. Each year takes half "
        "of each October to September rate, as if the electricity were bought "
        "evenly over the year. One rate is applied to all customers: the "
        "schedule by tariff was not read."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.uregni.gov.uk/files/uregni/documents/2026-09/PSO%20-%20Schedule%20of%20Charges%20-%20Oct%2026%20to%20Sept%2027.pdf"

    def formula(firm, period, parameters):
        rate = parameters(period).gov.uregni.public_service_obligation.rate
        mwh = electricity_mwh(firm, period)
        return where(in_northern_ireland(firm, period), mwh * rate, 0)
