from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_fuel_duty_horticultural_relief(Variable):
    value_type = float
    entity = Firm
    label = "Horticultural producers' fuel duty relief on the firm's red diesel (memo)"
    documentation = (
        "Memo line: the repayment to a horticultural producer of the duty "
        "paid, less the rebate, on heavy oil it uses to heat, or sterilise "
        "the growing medium in, a building or structure for growing "
        "horticultural produce mainly for sale (Hydrocarbon Oil Duties Act "
        "1979 s.17; HMRC Excise Notice 183). For red diesel that is the "
        "rebated rate, gov.hmrc.fuel_duty.rebated_gas_oil, times "
        "firm_fuel_duty_horticultural_relief_litres. Those litres are not in "
        "firm_rebated_gas_oil_litres and bear no net duty, so nothing is "
        "taken off firm_fuel_duty_borne; this line is in no total and is not "
        "support. Fuel oil is not modelled. Negative inputs count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Hydrocarbon Oil Duties Act 1979, section 17",
            href="https://www.legislation.gov.uk/ukpga/1979/5/section/17",
        ),
        dict(
            title="HMRC, Repayment of excise duty on heavy oil used to grow horticultural produce (Excise Notice 183)",
            href="https://www.gov.uk/guidance/repayment-of-excise-duty-on-heavy-oil-used-to-grow-horticultural-produce-excise-notice-183",
        ),
    ]

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.fuel_duty
        litres = max_(firm("firm_fuel_duty_horticultural_relief_litres", period), 0)
        return litres * p.rebated_gas_oil
