from policyengine_uk.model_api import *


class firm_special_tax_site_special_rate_share(Variable):
    value_type = float
    entity = Firm
    label = "Share of new special-rate plant for use in a special tax site"
    documentation = (
        "Share of firm_capex_special_rate_new for use primarily in a special "
        "tax site (CAA 2001 s.45O). Leave out spend before the site's "
        "designation (Condition A) or after its sunset date (Condition D), "
        "and the part for use outside the site where s.45Q applies. "
        "Main-rate plant is not covered: full expensing (100%) and the "
        "super-deduction (130%) are never below the site allowance."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    default_value = 0
    reference = "https://www.legislation.gov.uk/ukpga/2001/2/section/45O"
