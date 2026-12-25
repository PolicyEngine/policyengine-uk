from policyengine_uk.model_api import *


class statutory_paternity_pay_continuous_employment(Variable):
    value_type = bool
    entity = Person
    label = "Has the continuous employment Statutory Paternity Pay needs"
    documentation = (
        "Whether the person has worked for the same employer for at least 26 "
        "weeks up to and including the 15th week before the week the baby is "
        "due, and still did when it was born."
        " If birth before the 14th week before the expected birth week "
        "prevents meeting the ordinary conditions, enter whether the person "
        "would have completed the 26 weeks by the usual qualifying week "
        "had the birth not been early."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/2822/regulation/5",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/171ZA",
        "https://www.legislation.gov.uk/ukpga/1992/7/section/167ZA",
    )
