"""Read the national DHSC budget on a date in policy tests."""

from policyengine_core.reforms import Reform

from policyengine_uk.model_api import DAY, GBP, Household, Variable


class dhsc_budget_on_date(Variable):
    label = "DHSC budget on the date"
    value_type = float
    entity = Household
    definition_period = DAY
    unit = GBP

    def formula(household, period, parameters):
        return parameters(period).gov.dhsc.spending * 1e9


class expose_dhsc_budget(Reform):
    def apply(self):
        self.add_variable(dhsc_budget_on_date)
