from policyengine_uk.model_api import *


class firm_agricultural_wales_grade_d_pay(Variable):
    value_type = float
    entity = Firm
    label = "Pay for hours worked by Welsh agricultural grade D workers"
    documentation = (
        "Gross pay the firm pays for firm_agricultural_wales_grade_d_hours, before "
        "any top-up to the agricultural minimum. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/wsi/2025/293/made",
        "https://www.gov.wales/agricultural-wages-minimum-rates-pay",
    )
