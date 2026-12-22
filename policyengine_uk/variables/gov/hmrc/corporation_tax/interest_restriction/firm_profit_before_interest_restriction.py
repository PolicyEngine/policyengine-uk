from policyengine_uk.model_api import *


class firm_profit_before_interest_restriction(Variable):
    value_type = bool
    entity = Firm
    label = "Firm supplied profit is before the corporate interest restriction"
    documentation = (
        "Whether the firm's supplied profits (firm_taxable_trading_profit and "
        "firm_non_trading_profits) deduct all of its tax-interest expense for "
        "the year and no reactivated interest, that is, are before the "
        "corporate interest restriction. Then firm_cir_profit_adjustment adds "
        "the full disallowance less reactivation. False by default: the "
        "supplied profit is the tax-return figure, already after the "
        "restriction, and only a change from the baseline is added, so the "
        "restriction is not counted twice."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = "https://www.legislation.gov.uk/ukpga/2010/8/section/373"
