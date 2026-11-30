from policyengine_uk.model_api import *


class statutory_maternity_pay_average_weekly_earnings(Variable):
    label = "Statutory Maternity Pay average weekly earnings"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    default_value = -1
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/164"
    documentation = "Normal gross earnings in pounds per week for the statutory relevant period, usually eight weeks. A negative value denotes missing information."
