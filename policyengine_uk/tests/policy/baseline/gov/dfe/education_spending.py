from policyengine_uk.model_api import GBP, YEAR, Household, Reform, Variable


class education_spending_budget(Variable):
    value_type = float
    entity = Household
    definition_period = YEAR
    label = "Department for Education budget in billions of pounds"
    unit = GBP

    def formula(household, period, parameters):
        return parameters(period).gov.dfe.education_spending


class read_education_spending_budget(Reform):
    """Expose the national budget parameter to the policy test runner."""

    def apply(self):
        self.add_variable(education_spending_budget)
