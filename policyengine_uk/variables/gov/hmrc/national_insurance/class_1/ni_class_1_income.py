from policyengine_uk.model_api import *


class ni_class_1_income(Variable):
    label = "ni_class_1_income"
    documentation = "Income subject to NI Class 1 contributions."
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    adds = [
        "employment_income",
        "salary_sacrifice_pension_ni_excess",
        "statutory_sick_pay",
        "statutory_maternity_pay_received",
        "statutory_paternity_pay_received",
    ]  # Employee pension contributions are not deducted
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/3"
