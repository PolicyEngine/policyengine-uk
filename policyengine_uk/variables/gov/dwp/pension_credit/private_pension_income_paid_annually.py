from policyengine_uk.model_api import *


class private_pension_income_paid_annually(Variable):
    label = "Private pension income paid in a single payment for a year"
    entity = Person
    definition_period = YEAR
    value_type = bool
    documentation = (
        "Set when private_pension_income represents one payment for a year. "
        "Pension Credit converts that payment to weekly cash. Other private "
        "pension income enters the calculation as an annual-equivalent amount "
        "on the weekly assessment basis."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/17",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/24A",
        "https://www.legislation.gov.uk/nisr/2003/28/regulation/17",
        "https://www.legislation.gov.uk/nisr/2003/28/regulation/24A",
    )
