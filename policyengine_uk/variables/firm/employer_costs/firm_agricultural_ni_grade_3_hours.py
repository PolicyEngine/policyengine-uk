from policyengine_uk.model_api import *


class firm_agricultural_ni_grade_3_hours(Variable):
    value_type = float
    entity = Firm
    label = "Hours worked by Northern Ireland agricultural grade 3 workers"
    documentation = (
        "Annual basic hours worked by the firm's Northern Ireland agricultural grade "
        "3 workers, excluding overtime. firm_agricultural_wage_cost compares "
        "firm_agricultural_ni_grade_3_pay with these hours at "
        "gov.daera.agricultural_wages.grade_3. Enter each hour in one agricultural "
        "block or one firm_low_paid_* block, never both. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "hour"
    reference = "https://www.daera-ni.gov.uk/articles/awb-agricultural-rates-pay-orders-and-reports"
