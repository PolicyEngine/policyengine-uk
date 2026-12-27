from policyengine_uk.model_api import *


class firm_unfair_dismissal_service_years_41_and_over(Variable):
    value_type = float
    entity = Firm
    label = "Years of service aged 41 and over of employees awarded a basic award"
    documentation = (
        "For employees the firm dismissed unfairly in the year and must "
        "pay a basic award, the total years of continuous service in "
        "which each was aged 41 and over, counting back from the "
        "effective date of termination, at most 20 years each in all. Do "
        "not include dismissals for a protected reason (enter them in "
        "firm_unfair_dismissals_protected_reason) or redundancy "
        "dismissals whose redundancy pay already covers the basic award. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
