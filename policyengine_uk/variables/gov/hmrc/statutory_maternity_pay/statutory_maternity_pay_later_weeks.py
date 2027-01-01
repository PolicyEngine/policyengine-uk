from policyengine_uk.model_api import *
import numpy as np


class statutory_maternity_pay_later_weeks(Variable):
    value_type = float
    entity = Person
    label = "Weeks of Statutory Maternity Pay after the first six in the year"
    documentation = (
        "Calculation starts in 2015-16. For earlier years enter the annual amount. "
        "Enter the qualifying tax year for every payment year or calculated "
        "pay is zero. "
        "How many weeks of Statutory Maternity Pay after the first six, at "
        "most 33, fall in the tax year. They pay the flat rate, or 90% of "
        "average weekly earnings if that is lower. Enter part of a week in "
        "sevenths. It applies only to the year it is entered for. "
        "Enter one number for the year, not one for a month. "
        "After entering an annual amount, "
        "enter both week counts, including zeros. "
        "With incomplete weeks the earlier amount continues only in data."
    )
    definition_period = YEAR
    unit = "week"
    reference = ("https://www.legislation.gov.uk/ukpga/1992/4/section/166",)

    # A formula, though it only gives the default: an input without one would
    # carry into later years, and be paid again.
    def formula(person, period, parameters):
        return np.zeros(person.count)
