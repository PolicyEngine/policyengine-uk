from policyengine_uk.model_api import *


class statutory_paternity_pay_qualifying_year(Variable):
    value_type = int
    entity = Person
    label = "Tax year of the qualifying week for Statutory Paternity Pay"
    documentation = (
        "The year in which the tax year holding the 15th week before the baby "
        "is due begins, such as 2025 for 2025-26. That year's lower earnings "
        "limit applies. The default, 0, means the year the pay is for. The "
        "model holds limits from 2015-16, and takes that year's for an earlier "
        "one."
    )
    definition_period = YEAR
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/171ZA",
        "https://www.legislation.gov.uk/ukpga/1992/7/section/167ZA",
    )
