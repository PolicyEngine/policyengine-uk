from policyengine_uk.model_api import *


class maternity_allowance_assessed_weeks_in_work(Variable):
    value_type = int
    entity = Person
    label = "Weeks in work in the 66 weeks before the week the baby is due"
    documentation = (
        "The number of those 66 weeks in which she was employed or "
        "self-employed for any part of the week. For PARTNERS_BUSINESS, the "
        "number of weeks in which she worked with her spouse or civil partner "
        "and for which that person paid Class 2 contributions or is treated "
        "as having paid them."
    )
    definition_period = YEAR
    unit = "week"
    quantity_type = STOCK
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/35",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/35B",
    )
