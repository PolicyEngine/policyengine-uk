from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_fuel_duty_rural_relief(Variable):
    value_type = float
    entity = Firm
    label = "Rural fuel duty relief on the firm's road fuel"
    documentation = (
        "The 5p a litre the retailer claims on unleaded petrol and fully "
        "duty-paid diesel sold in a rural fuel duty relief area and must pass "
        "on in the pump price (Hydrocarbon Oil and Biofuels (Road Fuel in "
        "Defined Areas) (Reliefs) Regulations 2011; HMRC Notice 2001): "
        "gov.hmrc.fuel_duty.rural_fuel_duty_relief, the rate household "
        "fuel_duty reads, times firm_fuel_duty_rural_relief_litres, counting "
        "at most firm_petrol_diesel_litres. It lowers firm_fuel_duty_borne. "
        "A relief, not support. Negative inputs count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="HMRC, Rural Fuel Duty relief scheme (Notice 2001)",
            href="https://www.gov.uk/guidance/rural-duty-relief-scheme-notice-2001",
        ),
    ]

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.fuel_duty
        road = max_(firm("firm_petrol_diesel_litres", period), 0)
        rural = max_(firm("firm_fuel_duty_rural_relief_litres", period), 0)
        return min_(rural, road) * p.rural_fuel_duty_relief
