from policyengine_uk.model_api import *


class statutory_maternity_pay_standard_rate_weeks(Variable):
    label = "Statutory Maternity Pay weeks in the standard-rate period"
    entity = Person
    definition_period = YEAR
    value_type = float
    default_value = -1
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/164"
    documentation = "Payable weeks in the model year after the first six weeks of the claim. Allocate cross-year weeks to the relevant year. A negative value denotes missing information."
