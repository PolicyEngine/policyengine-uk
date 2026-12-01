from policyengine_uk.model_api import *


class student_maintenance_loan_maximum(Variable):
    value_type = float
    entity = Person
    label = "Verified maximum student maintenance loan"
    documentation = (
        "Maximum maintenance loan available to this student before reductions "
        "for means or grants, including any increase for additional weeks. "
        "Enter the maintenance component after excluding tuition and special "
        "support. Zero confirms that no maintenance loan is available. "
        "Omit this input to use the supported English schedule."
    )
    definition_period = YEAR
    unit = GBP
    default_value = -1
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/69"
