from policyengine_uk.model_api import *


class firm_mineral_extraction_unrelieved_expenditure(Variable):
    value_type = float
    entity = Firm
    label = (
        "Firm unrelieved mineral extraction expenditure other than on mineral assets"
    )
    documentation = (
        "For a mineral extraction trade, the unrelieved qualifying "
        "expenditure other than on acquiring mineral assets (for example, on "
        "mineral exploration and access) less total disposal receipts for "
        "the year (UQE less TDR in section 418(1) of the Capital Allowances "
        "Act 2001), summed over the sources of mineral deposits. Not also in "
        "any firm_capex_* input. "
        "An amount not already deducted in firm_taxable_trading_profit or firm_non_trading_profits. "
        "Amount supplied. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2001/2/section/418"
