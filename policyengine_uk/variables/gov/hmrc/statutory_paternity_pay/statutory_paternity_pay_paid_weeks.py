from policyengine_uk.model_api import *
import numpy as np


class statutory_paternity_pay_paid_weeks(Variable):
    value_type = float
    entity = Person
    label = "Weeks of Statutory Paternity Pay in the year"
    documentation = (
        "Calculation starts in 2015-16. For earlier years enter the annual amount. "
        "Enter the qualifying tax year for every payment year or calculated "
        "pay is zero. "
        "How many of the two weeks of Statutory Paternity Pay fall in the tax "
        "year. Enter part of a week in sevenths. It applies only to the year "
        "it is entered for. "
        "Enter one number for the year, not one for a month."
    )
    definition_period = YEAR
    unit = "week"
    reference = ("https://www.legislation.gov.uk/ukpga/1992/4/section/171ZE",)

    # A formula, though it only gives the default: an input without one would
    # carry into later years, and be paid again.
    def formula(person, period, parameters):
        return np.zeros(person.count)
