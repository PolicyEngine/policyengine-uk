from policyengine_uk.model_api import *
import numpy as np


class statutory_paternity_pay_paid_weeks(Variable):
    value_type = float
    entity = Person
    label = "Weeks of Statutory Paternity Pay in the year"
    documentation = (
        "Enter the qualifying tax year if different from the payment year "
        "and not established by continuing leave. "
        "How many of the two weeks of Statutory Paternity Pay fall in the tax "
        "year. Enter part of a week in sevenths. It applies only to the year "
        "it is entered for."
    )
    definition_period = YEAR
    unit = "week"
    reference = ("https://www.legislation.gov.uk/ukpga/1992/4/section/171ZE",)

    # A formula, though it only gives the default: an input without one would
    # carry into later years, and be paid again.
    def formula(person, period, parameters):
        return np.zeros(person.count)
