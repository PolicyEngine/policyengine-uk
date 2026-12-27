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
        "so this can be negative. Modelled from 2027-28 only: each earlier "
        "year has a half-year whose rate was not read, so the 0 there is a "
        "gap, not a zero charge. The one rate read for those years, -0.682p a "
        "kWh from October 2024 to September 2025, is a refund over the second "
        "half of 2024-25 and the first half of 2025-26; whether either year "
        "nets to a refund depends on the half not read. One rate is applied to "
        "all customers: the schedule by tariff was not read."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.uregni.gov.uk/files/uregni/documents/2026-09/PSO%20-%20Schedule%20of%20Charges%20-%20Oct%2026%20to%20Sept%2027.pdf"

    def formula(firm, period, parameters):
        rate = parameters(period).gov.uregni.public_service_obligation.rate
        mwh = electricity_mwh(firm, period)
        return where(in_northern_ireland(firm, period), mwh * rate, 0)
