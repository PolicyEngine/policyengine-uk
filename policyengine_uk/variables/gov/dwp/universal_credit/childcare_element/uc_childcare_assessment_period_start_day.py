from policyengine_uk.model_api import *


class uc_childcare_assessment_period_start_day(Variable):
    value_type = int
    default_value = 1
    entity = BenUnit
    label = "Day the Universal Credit childcare assessment period starts"
    definition_period = MONTH
    documentation = (
        "Day of the month on which the assessment period begins. It "
        "defaults to the first day for a calendar-month assessment period."
    )
