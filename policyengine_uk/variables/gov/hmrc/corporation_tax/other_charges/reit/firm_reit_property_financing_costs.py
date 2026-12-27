from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_reit_property_financing_costs(Variable):
    value_type = float
    entity = Firm
    label = "Firm UK REIT property financing costs"
    documentation = (
        "For a UK real estate investment trust, the property financing "
        "costs of its property rental business for the accounting period, "
        "as used in the profit to financing cost ratio of CTA 2010 section "
        "543. Leave 0 for a company that is not a UK REIT. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2010/4/section/543"
