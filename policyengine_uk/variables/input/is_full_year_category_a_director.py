from policyengine_uk.model_api import *


class is_full_year_category_a_director(Variable):
    label = "Full-year category A director, one employment (NI liability in 2022–23 only, carer earnings in 2015–16 to 2026–27)"
    documentation = (
        "Set true for a director in one employment and category A throughout "
        "the tax year. This changes NI liability only in 2022–23. Without "
        "this flag the Great Britain carer earnings test assumes an employee "
        "in one job with pay spread evenly over the year. "
        "For a part-year appointment, enter the contributions actually paid in "
        "ni_class_1_employee instead. That amount may be 0."
    )
    entity = Person
    definition_period = YEAR
    value_type = bool
    default_value = False
    reference = [
        "https://www.gov.uk/employee-directors",
        "https://www.gov.uk/guidance/rates-and-thresholds-for-employers-2022-to-2023",
    ]
