from policyengine_uk.model_api import *


class ni_class_1_employee(Variable):
    label = "NI Class 1 employee-side contributions"
    documentation = (
        "The carer earnings test deducts the contributions entered here. "
        "Without an entry it assumes one job in category A with pay spread "
        "evenly over the year. In Great Britain in 2022–23 and 2023–24 it "
        "assumes twelve equal monthly payments. A penny a week can decide the "
        "whole award, so near the earnings limit enter the contributions "
        "actually paid in the year. That matters most for uneven pay, weekly "
        "or four-weekly pay, two jobs or a part-year directorship, and the "
        "amount may be 0. For a full-year category A director in one "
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
