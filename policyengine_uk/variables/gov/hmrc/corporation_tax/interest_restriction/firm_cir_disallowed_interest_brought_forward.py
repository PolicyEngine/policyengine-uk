from policyengine_uk.model_api import *


class firm_cir_disallowed_interest_brought_forward(Variable):
    value_type = float
    entity = Firm
    label = "Firm disallowed interest brought forward"
    documentation = (
        "Tax-interest expense disallowed by the corporate interest restriction "
        "in earlier periods and not yet reactivated, which is carried forward "
        "without time limit and may be reactivated under sections 379 and 380 "
        "of TIOPA 2010 and paragraph 26 of its Schedule 7A. Where "
        "firm_profit_before_interest_restriction is true: an amount not already "
        "deducted in firm_taxable_trading_profit or firm_non_trading_profits. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/379",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/380",
    )
