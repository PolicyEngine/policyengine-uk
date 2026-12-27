from policyengine_uk.model_api import *


class firm_unfair_dismissal_weekly_pay(Variable):
    value_type = float
    entity = Firm
    label = "Average week's pay of employees awarded a basic award"
    documentation = (
        "Average gross week's pay of the employees in the "
        "firm_unfair_dismissal_service_years inputs, before the statutory "
        "limit; the rule applies the limit for the firm's region. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
