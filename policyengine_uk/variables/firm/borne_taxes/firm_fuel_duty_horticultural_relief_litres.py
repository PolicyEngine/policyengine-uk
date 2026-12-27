from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_fuel_duty_horticultural_relief_litres(Variable):
    label = "Red diesel used to heat horticultural production"
    documentation = (
        "Litres of rebated gas oil (red diesel) a horticultural producer uses "
        "in the year to heat, or to sterilise the growing medium in, a building "
        "or structure for growing horticultural produce mainly for sale. The "
        "duty paid on it, less the rebate, is repaid (Hydrocarbon Oil Duties "
        "Act 1979 s.17), so it bears no net duty and adds nothing to "
        "firm_fuel_duty_borne: leave it out of firm_rebated_gas_oil_litres. The "
        "value of the repayment is the memo line "
        "firm_fuel_duty_horticultural_relief. Fuel oil, which the model does "
        "not hold, is left out. Defaults to 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "litre"
    reference = "https://www.legislation.gov.uk/ukpga/1979/5/section/17"
