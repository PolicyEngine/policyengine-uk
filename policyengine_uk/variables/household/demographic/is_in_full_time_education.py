from policyengine_uk.model_api import *


class is_in_full_time_education(Variable):
    value_type = bool
    entity = Person
    label = "On a full-time course of education or training"
    documentation = (
        "Whether this person undertakes a full-time course of study or "
        "training, including the vacations within the course. It stays false "
        "until a user or dataset sets it, and no formula derives it. It "
        "records whether the course is full-time. The model uses this input "
        "for Universal Credit's education rules (uc_receiving_education) and "
        "for the student exemption from local Council Tax Reduction "
        "non-dependant deductions."
    )
    definition_period = YEAR
    set_input = set_input_dispatch_by_period
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/12",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/13",
    )
