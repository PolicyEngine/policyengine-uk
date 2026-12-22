from policyengine_uk.model_api import *


class firm_research_and_development_capital_expenditure(Variable):
    value_type = float
    entity = Firm
    label = "Firm qualifying capital expenditure on research and development"
    documentation = (
        "Capital expenditure in the year on research and development related "
        "to the firm's trade that qualifies under Part 6 of the Capital "
        "Allowances Act 2001 (not land), less any "
        "disposal value brought into account for the same assets in the year "
        "(s.441(1)(b)). Not also in any firm_capex_* input. "
        "An amount not already deducted in firm_taxable_trading_profit or firm_non_trading_profits. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2001/2/section/441"
