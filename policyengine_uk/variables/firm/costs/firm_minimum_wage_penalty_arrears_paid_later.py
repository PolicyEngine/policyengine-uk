from policyengine_uk.model_api import *


class firm_minimum_wage_penalty_arrears_paid_later(Variable):
    value_type = float
    entity = Firm
    label = "Minimum wage arrears in notices whose penalty was paid later"
    documentation = (
        "As firm_minimum_wage_penalty_arrears_paid_promptly, for penalties "
        "paid after 14 days. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
