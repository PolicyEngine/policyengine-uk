from policyengine_uk.model_api import *


class firm_charitable_donations(Variable):
    value_type = float
    entity = Firm
    label = "Firm qualifying charitable donations made"
    documentation = (
        "Qualifying charitable donations the company makes in the year: "
        "payments and gifts that qualify under CTA 2010 Part 6. An amount not already deducted in "
        "firm_taxable_trading_profit or firm_non_trading_profits. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2010/4/part/6"
