from policyengine_uk.model_api import *


class firm_minimum_wage_penalty_arrears_paid_promptly(Variable):
    value_type = float
    entity = Firm
    label = "Minimum wage arrears in notices whose penalty was paid within 14 days"
    documentation = (
        "Arrears in notices of underpayment whose penalty the firm paid "
        "within 14 days in the year, counting at most £10,000 for any one "
        "worker and leaving out notices at the £100 minimum (arrears of £50 "
        "or less). The £20,000 cap per worker is applied through this "
        "limit, so the result is too high if more is entered for a worker. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
