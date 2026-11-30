from policyengine_uk.model_api import *


class statutory_maternity_pay_employment_weeks(Variable):
    label = "Statutory Maternity Pay weeks of continuous employment"
    entity = Person
    definition_period = YEAR
    value_type = int
    default_value = -1
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/164"
    documentation = "Weeks of continuous employment with the paying employer up to the statutory qualifying week. Apply the special rules for early birth when relevant. A negative value denotes missing information."
