from policyengine_uk.model_api import *


class firm_agricultural_scotland_hours(Variable):
    value_type = float
    entity = Firm
    label = "Hours worked by Scottish agricultural workers"
    documentation = (
        "Annual basic hours worked by the firm's Scottish agricultural workers, "
        "excluding overtime. firm_agricultural_wage_cost compares "
        "firm_agricultural_scotland_pay with these hours at "
        "gov.scottish_government.agricultural_wages.minimum_rate. Enter each hour in "
        "one agricultural block or one firm_low_paid_* block, never both. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "hour"
    reference = "https://www.gov.scot/publications/agricultural-wages-scotland-order-no-73-2026/pages/2/"
