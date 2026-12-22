from policyengine_uk.model_api import *


class firm_minimum_wage_penalty_minimum_notices_paid_later(Variable):
    value_type = float
    entity = Firm
    label = "Minimum wage notices at the minimum penalty, paid later"
    documentation = (
        "The number of notices of underpayment at the £100 minimum penalty "
        "that the firm paid after 14 days in the year. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
