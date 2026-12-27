from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_household_income import (
    household_income_for_dependants_grants,
)


class adult_dependants_grant_household_income(Variable):
    value_type = float
    entity = Person
    label = "Adult Dependants' Grant household income"
    documentation = (
        "Household income used for Adult Dependants' Grant assessment. This can be set explicitly in simulations. "
        "By default, the model uses the maintenance-loan assessed household income where that is entered. Otherwise it is "
        "an older estimate, with the student's own pay and without the parents in a rented home."
    )
    definition_period = YEAR
    unit = GBP
    set_input = set_input_dispatch_by_period

    def formula(person, period, parameters):
        return household_income_for_dependants_grants(person, period, parameters)
