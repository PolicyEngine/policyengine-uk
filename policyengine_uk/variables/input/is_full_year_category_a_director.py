from policyengine_uk.model_api import *


class is_full_year_category_a_director(Variable):
    label = "Full-year category A director, one employment (NI liability in 2022–23 only, carer earnings in 2015–16 to 2026–27)"
    documentation = (
        "Set true for a director in one employment and category A throughout "
        "the tax year. This changes NI liability only in 2022–23. Without "
        "this flag the Great Britain carer earnings test assumes an employee. "
        "The estimate assumes one job with twelve equal monthly payments in "
        "category A. Anything else, two jobs included, needs the contributions "
        "actually paid in ni_class_1_employee, and that may be 0. "
        "Enter actual contributions for weekly or uneven pay or a part-year appointment."
    )
    entity = Person
    definition_period = YEAR
    value_type = bool
    default_value = False
    reference = [
        "https://www.gov.uk/employee-directors",
        "https://www.gov.uk/guidance/rates-and-thresholds-for-employers-2022-to-2023",
    ]
