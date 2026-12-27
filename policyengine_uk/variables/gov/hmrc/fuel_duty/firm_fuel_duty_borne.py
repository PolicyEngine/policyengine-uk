from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_fuel_duty_borne(Variable):
    value_type = float
    entity = Firm
    label = "Fuel duty borne by the firm"
    documentation = (
        "Fuel duty in the price of the fuel the firm buys: its road petrol "
        "and diesel litres at the full rate, its red diesel litres at the "
        "rebated rate, and its road fuel LPG and natural gas kilograms at "
        "their rates, with the gov.hmrc.fuel_duty rates day-weighted over "
        "the fiscal year. The person liable is the one who releases the "
        "fuel for home use (Hydrocarbon Oil Duties Act 1979 s.6), and the "
        "firm bears the duty through the price, so this is not in firm_tax "
        "or firm_only_tax: it is a term of firm_borne_tax. The supplier's "
        "liability is not modelled as well. Rural fuel duty relief is not "
        "applied. Negative inputs count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Hydrocarbon Oil Duties Act 1979, section 6",
            href="https://www.legislation.gov.uk/ukpga/1979/5/section/6",
        ),
        dict(
            title="Hydrocarbon Oil Duties Act 1979, section 8",
            href="https://www.legislation.gov.uk/ukpga/1979/5/section/8",
        ),
        dict(
            title="Hydrocarbon Oil Duties Act 1979, section 11",
            href="https://www.legislation.gov.uk/ukpga/1979/5/section/11",
        ),
    ]

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.fuel_duty
        road = max_(firm("firm_petrol_diesel_litres", period), 0)
        red = max_(firm("firm_rebated_gas_oil_litres", period), 0)
        lpg = max_(firm("firm_lpg_kg", period), 0)
        natural_gas = max_(firm("firm_natural_gas_kg", period), 0)
        return (
            road * p.petrol_and_diesel
            + red * p.rebated_gas_oil
            + lpg * p.lpg
            + natural_gas * p.natural_gas
        )
