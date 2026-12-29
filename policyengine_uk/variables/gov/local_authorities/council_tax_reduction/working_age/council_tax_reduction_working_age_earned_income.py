from policyengine_uk.model_api import *


class council_tax_reduction_working_age_earned_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age council tax reduction net earned income"
    documentation = (
        "Annual net earnings of the applicant and partner for a working-age "
        "council tax reduction claim in Scotland or Wales and for the "
        "Schedule 7 disregard in Merton, Newham and Kingston upon Thames. "
        "This is the sum of their net earnings before any disregard."
    )
    definition_period = YEAR
    unit = GBP
    adds = ["council_tax_reduction_working_age_person_earned_income"]
