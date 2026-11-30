from policyengine_uk.model_api import *


class receives_war_pension_mobility_supplement(Variable):
    label = "Receives War Pension Mobility Supplement"
    documentation = "Whether the person receives War Pension Mobility Supplement for the Disability Cost of Living Payment."
    entity = Person
    definition_period = YEAR
    value_type = bool
    reference = (
        "https://www.legislation.gov.uk/ukpga/2022/38/section/5/enacted",
        "https://www.legislation.gov.uk/ukpga/2023/7/section/5/enacted",
    )
