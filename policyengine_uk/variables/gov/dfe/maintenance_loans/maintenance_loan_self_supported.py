from policyengine_uk.model_api import *


class maintenance_loan_self_supported(Variable):
    value_type = bool
    entity = Person
    label = "Student supported themselves for three years before the course"
    documentation = (
        "Enter true for at least three years in total of self-support from "
        "earnings before the first academic year, including qualifying periods "
        "under Schedule 4 paragraph 2(1)(k). Enter false for less. If omitted, "
        "assume dependence unless another independence condition applies."
    )
    default_value = False
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4/paragraph/2"
