from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_household_income import (
    household_income_with_own_pay,
)


class parents_learning_allowance_household_income(Variable):
    value_type = float
    entity = Person
    label = "Parents' Learning Allowance household income"
    documentation = (
        "Household income used for Parents' Learning Allowance assessment. This can be set explicitly in simulations. "
        "By default, the model uses the maintenance-loan assessed household-income proxy, "
        "with the student's own pay left in."
    )
    definition_period = YEAR
    unit = GBP
    set_input = set_input_dispatch_by_period

    def formula(person, period, parameters):
        return household_income_with_own_pay(person, period, parameters)
