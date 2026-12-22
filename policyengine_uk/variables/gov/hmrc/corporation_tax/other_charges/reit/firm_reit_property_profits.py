from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_reit_property_profits(Variable):
    value_type = float
    entity = Firm
    label = "Firm UK REIT property profits"
    documentation = (
        "For a UK real estate investment trust, the property profits of its"
        " property rental business for the accounting period, as used in "
        "the profit to financing cost ratio of CTA 2010 section 543 (for a "
        "group REIT, those of the group's UK property rental business). "
        "These profits are exempt from corporation tax under the REIT "
        "regime, so they are not part of firm_taxable_trading_profit or "
        "firm_non_trading_profits. Leave 0 for a company that is not a UK "
        "REIT. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2010/4/section/543"
