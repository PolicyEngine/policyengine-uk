from policyengine_uk.model_api import *


class maternity_allowance_assisting_weeks(Variable):
    label = "Weeks assisting a self-employed partner"
    entity = Person
    definition_period = YEAR
    value_type = int
    default_value = -1
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/35B"
    documentation = "Number of weeks in the 66-week test period that meet the unpaid-assistance conditions, including the spouse or civil partner's Class 2 contribution condition. A negative value denotes missing information."
