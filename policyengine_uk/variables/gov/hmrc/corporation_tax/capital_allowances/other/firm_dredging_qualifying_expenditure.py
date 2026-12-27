from policyengine_uk.model_api import *


class firm_dredging_qualifying_expenditure(Variable):
    value_type = float
    entity = Firm
    label = "Firm qualifying dredging expenditure in its writing-down period"
    documentation = (
        "Qualifying capital expenditure on dredging for a qualifying trade "
        "(Capital Allowances Act 2001 Part 10), summed over the spend whose "
        "25-year writing-down period includes the year (s.487(2)) and on "
        "which allowances are not yet used up. Not also in any firm_capex_* "
        "input. "
        "An amount not already deducted in firm_taxable_trading_profit or firm_non_trading_profits. "
        "Amount supplied. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2001/2/section/487"
