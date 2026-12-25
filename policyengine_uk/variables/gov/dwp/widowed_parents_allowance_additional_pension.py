from policyengine_uk.model_api import *


class widowed_parents_allowance_additional_pension(Variable):
    value_type = float
    entity = Person
    label = "Additional pension within Widowed Parent's Allowance"
    documentation = (
        "The part of `widowed_parents_allowance` that is additional pension "
        "(SSCBA 1992 s. 39C(1) and (4)). It doesn't overlap with other benefits "
        "(regulations 4(2)(f) and 12 of the Social Security (Overlapping "
        "Benefits) Regulations 1979). Reports give the whole payment, so it is "
        "nil unless entered, and the whole payment then overlaps."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/39C",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/4",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/12",
    )
