from policyengine_uk.model_api import *


class firm_capex_zero_emission_goods_vehicles(Variable):
    value_type = float
    entity = Firm
    label = "Firm expenditure on zero-emission goods vehicles"
    documentation = (
        "Expenditure in the year on new and unused zero-emission goods "
        "vehicles qualifying for the first-year allowance under section 45DA "
        "of the Capital Allowances Act 2001, after the exclusions in section "
        "45DB (undertakings in difficulty, fishery, aquaculture and waste "
        "activities, and expenditure met by State aid) and within the EUR 85 "
        "million limit on an undertaking's total qualifying expenditure "
        "(section 212T), which the model does not apply. Not also in any "
        "firm_capex_* input, such as firm_capex_main_pool_new. Spend from 1 "
        "April 2025 gets no allowance here; enter it in "
        "firm_capex_main_pool_new instead. "
        "An amount not already deducted in firm_taxable_trading_profit or firm_non_trading_profits. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/45DA",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/45DB",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/212T",
    )
