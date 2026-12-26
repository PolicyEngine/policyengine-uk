from policyengine_uk.model_api import *


class ni_class_1_employee(Variable):
    label = "NI Class 1 employee-side contributions"
    documentation = (
        "Enter actual employee Class 1 contributions for weekly or uneven pay "
        "or a part-year directorship. They take precedence in the carer "
        "earnings test. Otherwise the Great Britain estimate assumes twelve "
        "equal monthly payments. For a full-year category A director in one "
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
