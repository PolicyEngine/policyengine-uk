from policyengine_uk.model_api import *


class maintenance_loan_final_year(Variable):
    value_type = bool
    entity = Person
    label = "Final year of a non-intensive course"
    documentation = (
        "Enter true for the final year of a non-intensive course. "
        "Leave false for a one-year graduate-entry or postgraduate initial "
        "teacher training course (regulation 68(f))."
    )
    definition_period = YEAR
    default_value = False
    set_input = set_input_dispatch_by_period
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/80A/2026-08-01"
    )
