from policyengine_uk.model_api import *


class firm_agricultural_scotland_pay(Variable):
    value_type = float
    entity = Firm
    label = "Pay for hours worked by Scottish agricultural workers"
    documentation = (
        "Gross pay the firm pays for firm_agricultural_scotland_hours, before any "
        "top-up to the agricultural minimum. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.scot/publications/agricultural-wages-scotland-order-no-73-2026/pages/2/"
