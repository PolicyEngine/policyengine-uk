from policyengine_uk.model_api import *


class firm_unfair_dismissals_protected_reason(Variable):
    value_type = float
    entity = Firm
    label = "Unfair dismissals for a protected reason"
    documentation = (
        "The number of employees the firm dismissed unfairly in the year "
        "for a protected reason (such as health and safety or acting as "
        "an employee representative), for whom the minimum basic award "
        "applies. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
