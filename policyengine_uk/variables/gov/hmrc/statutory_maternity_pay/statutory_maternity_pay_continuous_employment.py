from policyengine_uk.model_api import *


class statutory_maternity_pay_continuous_employment(Variable):
    value_type = bool
    entity = Person
    label = "Has the continuous employment Statutory Maternity Pay needs"
    documentation = (
        "Whether the person has worked for the same employer for at least 26 "
        "weeks up to and including the 15th week before the week the baby is "
        "due."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/164",
        "https://www.legislation.gov.uk/ukpga/1992/7/section/160",
    )
