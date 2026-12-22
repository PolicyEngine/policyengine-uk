from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_fuel_duty_aviation_turbine_fuel_litres(Variable):
    label = "Aviation turbine fuel bought by the firm"
    documentation = (
        "Litres of aviation turbine fuel (kerosene) the firm buys in the year "
        "for use in aircraft other than for private pleasure flying. It is "
        "supplied rebated, with a rebate equal to the whole duty (Hydrocarbon "
        "Oil Duties Act 1979 s.11(1)(c)), so it bears no duty and adds nothing "
        "to firm_fuel_duty_borne. The value of the rebate is the memo line "
        "firm_fuel_duty_kerosene_rebate. Leave out kerosene used for private "
        "pleasure flying, for which the buyer pays HMRC an amount set by "
        "regulations (s.13AC); the model does not compute it. Defaults to 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "litre"
    reference = "https://www.legislation.gov.uk/ukpga/1979/5/section/11"
