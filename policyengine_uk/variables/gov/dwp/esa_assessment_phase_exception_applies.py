from policyengine_uk.model_api import *


class esa_assessment_phase_exception_applies(Variable):
    value_type = bool
    entity = Person
    label = "ESA regulation 7 assessment-phase exception applies"
    definition_period = YEAR
    documentation = "Supply whether the case meets the regulation 7 exception under the 2008 Employment and Support Allowance regulations for Great Britain or Northern Ireland."
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/paragraph/5",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5/paragraph/5",
    )
