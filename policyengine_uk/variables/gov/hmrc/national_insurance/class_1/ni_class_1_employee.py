from policyengine_uk.model_api import *


class ni_class_1_employee(Variable):
    label = "NI Class 1 employee-side contributions"
    documentation = (
        "Actual contributions take precedence in the Great Britain carer earnings test. "
        "The estimate assumes one job with twelve equal monthly payments in "
        "category A. Anything else, two jobs included, needs the contributions "
        "actually paid in ni_class_1_employee, and that may be 0. "
        "Enter actual contributions for weekly or uneven pay or a part-year "
        "directorship. For a full-year category A director in one "
        "employment, set is_full_year_category_a_director or enter actual NI."
    )
    entity = Person
    definition_period = MONTH
    value_type = float
    unit = GBP
    defined_for = "ni_class_1_primary_liable"
    adds = [
        "ni_class_1_employee_primary",
        "ni_class_1_employee_additional",
    ]
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/8"
