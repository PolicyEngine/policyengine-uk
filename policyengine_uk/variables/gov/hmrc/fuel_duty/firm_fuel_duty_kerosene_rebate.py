from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_fuel_duty_kerosene_rebate(Variable):
    value_type = float
    entity = Firm
    label = "Fuel duty rebate on the firm's heating kerosene and aviation fuel"
    documentation = (
        "Memo line: the value of the full rebate on the kerosene the firm "
        "burns for heating (firm_fuel_duty_heating_kerosene_litres) and the "
        "aviation turbine fuel it buys (firm_fuel_duty_aviation_turbine_fuel_"
        "litres). Kerosene is heavy oil other than fuel oil or gas oil, so its "
        "rebate equals the duty chargeable (Hydrocarbon Oil Duties Act 1979 "
        "s.11(1)(c)): the litres times the heavy oil rate, "
        "gov.hmrc.fuel_duty.petrol_and_diesel. Those litres bear no duty, so "
        "nothing is taken off firm_fuel_duty_borne; this line is in no total "
        "and is not support. Negative inputs count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Hydrocarbon Oil Duties Act 1979, section 11(1)(c)",
            href="https://www.legislation.gov.uk/ukpga/1979/5/section/11",
        ),
        dict(
            title="HMRC Oils Technical Manual HCOTEG12780 (marked kerosene and aviation turbine fuel: full rebate)",
            href="https://www.gov.uk/hmrc-internal-manuals/oils-technical-manual/hcoteg12780",
        ),
    ]

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.fuel_duty
        heating = max_(firm("firm_fuel_duty_heating_kerosene_litres", period), 0)
        aviation = max_(firm("firm_fuel_duty_aviation_turbine_fuel_litres", period), 0)
        return (heating + aviation) * p.petrol_and_diesel
