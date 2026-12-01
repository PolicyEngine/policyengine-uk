from policyengine_uk.model_api import *


class uc_employment_income_tax_paid(Variable):
    value_type = float
    entity = Person
    label = "Income tax paid in respect of employment for Universal Credit"
    documentation = (
        "Enter the employment income tax paid in the assessment period, "
        "including zero if no tax was paid. In an annual simulation, enter "
        "the total for the assessment periods represented by the model year. "
        "Leave it unset to use the model's estimate of the employment tax."
    )
    definition_period = YEAR
    unit = GBP
    default_value = -1
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/55",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/55",
    )
