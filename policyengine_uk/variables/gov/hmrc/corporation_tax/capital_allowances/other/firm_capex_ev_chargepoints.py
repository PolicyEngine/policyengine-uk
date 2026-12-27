from policyengine_uk.model_api import *


class firm_capex_ev_chargepoints(Variable):
    value_type = float
    entity = Firm
    label = "Firm expenditure on electric vehicle chargepoints"
    documentation = (
        "Expenditure in the year on new and unused plant and machinery "
        "installed solely for an electric vehicle charging point, qualifying "
        "for the first-year allowance under section 45EA of the Capital "
        "Allowances Act 2001. Not also in any firm_capex_* input, such as "
        "firm_capex_main_pool_new, where it would get full expensing as well. "
        "In 2016-17 supply only spending from 23 November 2016, when the "
        "allowance starts. Spend from 1 April 2027 gets no allowance here; enter it in "
        "firm_capex_main_pool_new instead. "
        "An amount not already deducted in firm_taxable_trading_profit or firm_non_trading_profits. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2001/2/section/45EA"
