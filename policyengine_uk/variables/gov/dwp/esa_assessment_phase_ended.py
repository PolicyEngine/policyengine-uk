from policyengine_uk.model_api import *


class esa_assessment_phase_ended(Variable):
    value_type = bool
    entity = Person
    label = "ESA assessment phase has ended"
    definition_period = YEAR
    documentation = "Supply whether the assessment phase has ended for the person's Employment and Support Allowance claim."
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/paragraph/5",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5/paragraph/5",
    )
