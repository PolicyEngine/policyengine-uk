from policyengine_uk.model_api import *


class maternity_allowance_employment_weeks(Variable):
    label = "Weeks of employment or self-employment"
    entity = Person
    definition_period = YEAR
    value_type = int
    default_value = -1
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/35"
    documentation = "Number of weeks with employment or registered self-employment in the 66-week test period. Count each week once. A negative value denotes missing information."
