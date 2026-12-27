from policyengine_uk.model_api import *


class firm_special_rate_new_expenditure_outside_special_tax_site(Variable):
    value_type = float
    entity = Firm
    label = (
        "Firm new special-rate plant not claimed under the special tax site allowance"
    )
    documentation = (
        "New special-rate plant and machinery left for the annual investment "
        "allowance, the special-rate first-year allowance and the special "
        "rate pool: firm_capex_special_rate_new less the spend claimed under "
        "the special tax site allowance."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2001/2/section/52A"

    def formula(firm, period, parameters):
        return firm("firm_capex_special_rate_new", period) - firm(
            "firm_special_tax_site_special_rate_expenditure", period
        )
