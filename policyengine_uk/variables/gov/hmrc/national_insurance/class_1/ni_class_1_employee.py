from policyengine_core.holders.helpers import set_input_divide_by_period

from policyengine_uk.model_api import *


class ni_class_1_employee(Variable):
    label = "NI Class 1 employee-side contributions"
    entity = Person
    definition_period = MONTH
    value_type = float
    unit = GBP
    defined_for = "ni_liable"
    adds = [
        "ni_class_1_employee_primary",
        "ni_class_1_employee_additional",
    ]
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/8"

    def set_input(holder, period, amount):
        set_input_divide_by_period(holder, period, amount)
        if period.unit == YEAR and period.size == 1:
            # Keep the annual input alongside the monthly allocation.
            # Dividing and summing in float32 can change its whole pence.
            holder._set(period, amount)
