from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_household_income import (
    income_of_student_among_grandparents,
)


class parents_learning_allowance_household_income(Variable):
    value_type = float
    entity = Person
    label = "Parents' Learning Allowance household income"
    documentation = (
        "Household income used for Parents' Learning Allowance assessment. This can be set explicitly in simulations. "
        "By default, the model uses the maintenance-loan assessed household income where that is entered, and otherwise "
        "an older estimate with the student's own pay. The grandparents' income is left out for a student who lives "
        "with their child in the grandparents' family, if the child's other parent doesn't live there and nobody "
        "young enough to be the student's child has income."
    )
    definition_period = YEAR
    unit = GBP
    set_input = set_input_dispatch_by_period

    def formula(person, period, parameters):
        return income_of_student_among_grandparents(
            person, period, parameters, only_child=False
        )
