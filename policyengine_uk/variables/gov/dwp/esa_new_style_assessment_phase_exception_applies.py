from policyengine_uk.model_api import *


class esa_new_style_assessment_phase_exception_applies(Variable):
    value_type = bool
    entity = Person
    label = "New-style ESA regulation 7 assessment-phase exception applies"
    definition_period = YEAR
    documentation = (
        "Supply whether the case meets the regulation 7 exception under the "
        "2013 Great Britain or 2016 Northern Ireland ESA regulations."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/379/regulation/7",
        "https://www.legislation.gov.uk/nisr/2016/219/regulation/7",
    )
