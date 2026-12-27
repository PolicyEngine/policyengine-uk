from policyengine_uk.model_api import *


class firm_agricultural_ni_grade_5_pay(Variable):
    value_type = float
    entity = Firm
    label = "Pay for hours worked by Northern Ireland agricultural grade 5 workers"
    documentation = (
        "Gross pay the firm pays for firm_agricultural_ni_grade_5_hours, before any "
        "top-up to the agricultural minimum. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.daera-ni.gov.uk/articles/awb-agricultural-rates-pay-orders-and-reports"
