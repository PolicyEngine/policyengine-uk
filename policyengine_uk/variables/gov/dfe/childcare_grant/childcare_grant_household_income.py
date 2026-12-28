from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_household_income import (
    income_of_student_among_grandparents,
)


class childcare_grant_household_income(Variable):
    value_type = float
    entity = Person
    label = "Childcare Grant household income"
    documentation = (
        "Household-income proxy for the Childcare Grant cutoff when no "
        "statutory dependants' income assessment is supplied. This can be "
        "set explicitly in simulations. By default it is the maintenance loan "
        "household income where that is entered, and otherwise an older "
        "estimate with the student's own pay. The grandparents' income is left "
        "out for a student whose only child lives with them in the "
        "grandparents' family and has no income, if the child's other parent "
        "doesn't live there and nobody else there is young enough to be the "
        "student's child."
    )
    definition_period = YEAR
    unit = GBP
    set_input = set_input_dispatch_by_period

    def formula(person, period, parameters):
        return income_of_student_among_grandparents(
            person, period, parameters, only_child=True
        )
