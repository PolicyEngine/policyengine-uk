from policyengine_uk.model_api import *


class statutory_paternity_pay_leave_weeks(Variable):
    label = "Statutory Paternity Pay weeks of payable leave"
    entity = Person
    definition_period = YEAR
    value_type = float
    default_value = -1
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/171ZA"
    documentation = "Payable paternity leave weeks in the model year. Allocate cross-year weeks to the relevant year. A negative value denotes missing information."
