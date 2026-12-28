from policyengine_uk.model_api import *


class maintenance_loan_academic_year_before_august(Variable):
    value_type = bool
    entity = Person
    label = "Academic year begins before 1 August"
    documentation = (
        "Enter true for a January, April or July start. "
        "The default assumes September. The care-leaver exemption starts one academic year later. Annual rates stay the same."
    )
    definition_period = YEAR
    default_value = False
    set_input = set_input_dispatch_by_period
    reference = "https://www.legislation.gov.uk/uksi/2026/130/regulation/2/made"
