from policyengine_uk.model_api import *


class firm_agricultural_wales_grade_e_hours(Variable):
    value_type = float
    entity = Firm
    label = "Hours worked by Welsh agricultural grade E workers"
    documentation = (
        "Annual basic hours worked by the firm's Welsh agricultural grade E workers, "
        "excluding overtime. firm_agricultural_wage_cost compares "
        "firm_agricultural_wales_grade_e_pay with these hours at "
        "gov.welsh_government.agricultural_wages.grade_e. Enter each hour in one "
        "agricultural block or one firm_low_paid_* block, never both. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "hour"
    reference = (
        "https://www.legislation.gov.uk/wsi/2025/293/made",
        "https://www.gov.wales/agricultural-wages-minimum-rates-pay",
    )
