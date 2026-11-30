from policyengine_uk.model_api import *


class receives_child_disability_payment(Variable):
    label = "Receives Child Disability Payment"
    documentation = "Whether the person receives Child Disability Payment for the Disability Cost of Living Payment."
    entity = Person
    definition_period = YEAR
    value_type = bool
    reference = (
        "https://www.legislation.gov.uk/ukpga/2022/38/section/5/enacted",
        "https://www.legislation.gov.uk/ukpga/2023/7/section/5/enacted",
    )
