from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_fuel_duty_heating_kerosene_litres(Variable):
    label = "Kerosene the firm burns for heating"
    documentation = (
        "Litres of rebated (marked) kerosene the firm buys in the year to burn "
        "for heating, including in an excepted machine used for heating. "
        "Kerosene is heavy oil other than fuel oil or gas oil, so it gets a "
        "rebate equal to the whole duty (Hydrocarbon Oil Duties Act 1979 "
        "s.11(1)(c)) and bears no duty: it adds nothing to "
        "firm_fuel_duty_borne. The value of the rebate is the memo line "
        "firm_fuel_duty_kerosene_rebate. Leave out kerosene used in an excepted "
        "machine other than for heating, which bears the red diesel rate "
        "(s.13AA(1) and (3)) and belongs in firm_rebated_gas_oil_litres, and "
        "aviation turbine fuel (firm_fuel_duty_aviation_turbine_fuel_litres). "
        "Defaults to 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "litre"
    reference = "https://www.legislation.gov.uk/ukpga/1979/5/section/11"
