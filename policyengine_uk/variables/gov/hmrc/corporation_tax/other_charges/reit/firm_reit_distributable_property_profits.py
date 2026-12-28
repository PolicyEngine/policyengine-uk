from policyengine_uk.model_api import *


class firm_reit_distributable_property_profits(Variable):
    value_type = float
    entity = Firm
    label = "Firm UK REIT property rental profits the 90% distribution rule reads"
    documentation = (
        "For a UK real estate investment trust, the profits of its property "
        "rental business for the accounting period, computed under CTA 2010 "
        "s.599 (for a group REIT, the group's UK profits in the s.532(2)(b) "
        "statement). It is not the s.543 measure in "
        "firm_reit_property_profits. The profits are exempt, so leave them "
        "out of firm_taxable_trading_profit and firm_non_trading_profits. "
        "Amount supplied. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/565",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/599",
    )
