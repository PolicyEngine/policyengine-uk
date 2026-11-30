from policyengine_uk.model_api import *


class is_full_year_category_a_director(Variable):
    label = "Full-year category A director, one employment (Class 1 NI, 2022–23 only)"
    documentation = (
        "Declares directorship and category A throughout the tax year in one "
        "employment. The 2022–23 Class 1 calculations use this to assess employee "
        "and employer contributions on an annual earnings period."
    )
    entity = Person
    definition_period = YEAR
    value_type = bool
    default_value = False
    reference = [
        "https://www.gov.uk/employee-directors",
        "https://www.gov.uk/guidance/rates-and-thresholds-for-employers-2022-to-2023",
    ]
