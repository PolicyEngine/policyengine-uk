from policyengine_uk.model_api import *


class maternity_allowance_leave_weeks(Variable):
    label = "Weeks of maternity leave for Maternity Allowance"
    entity = Person
    definition_period = YEAR
    value_type = float
    default_value = -1
    reference = "https://www.legislation.gov.uk/uksi/1987/416/regulation/3"
    documentation = "Number of weeks in the model year that meet the pay-period and claim conditions. Exclude weeks covered by Statutory Maternity Pay for the same pregnancy and allocate cross-year weeks to the relevant year. A negative value denotes missing information."
