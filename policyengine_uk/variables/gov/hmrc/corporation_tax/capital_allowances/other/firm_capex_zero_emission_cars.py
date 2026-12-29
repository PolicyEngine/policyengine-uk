from policyengine_uk.model_api import *


class firm_capex_zero_emission_cars(Variable):
    value_type = float
    entity = Firm
    label = "Firm expenditure on new zero-emission cars"
    documentation = (
        "Expenditure in the year on new and unused cars that are electrically "
        "propelled or have CO2 emissions of 0g/km, qualifying for the "
        "first-year allowance under section 45D of the Capital Allowances Act "
        "2001 and not excluded by section 46 (for example, cars for leasing). "
        "Not also in any firm_capex_* input. "
        "Spend from 1 April 2027 gets no allowance here; such cars belong in "
        "the main pool at the writing-down allowance, for which the model "
        "has no car input. "
        "An amount not already deducted in firm_taxable_trading_profit or firm_non_trading_profits. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2001/2/section/45D"
