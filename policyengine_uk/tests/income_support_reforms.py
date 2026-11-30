"""Reforms that policy YAML tests apply by dotted path (the `reforms` key)."""

from policyengine_core.reforms import Reform
from policyengine_uk.model_api import Person, Variable, WEEKS_IN_YEAR, YEAR, min_


class neutralise_income_support(Reform):
    """A reform that removes Income Support by neutralising income_support."""

    def apply(self):
        self.neutralize_variable("income_support")


class ordinary_private_pension_disregard(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Income Support disregard for ordinary private pension income"

    def formula(person, period, parameters):
        disregard = parameters(
            period
        ).gov.dwp.income_support.means_test.pension_disregard
        return min_(person("private_pension_income", period), disregard * WEEKS_IN_YEAR)


class expose_ordinary_private_pension_disregard(Reform):
    """Expose the legacy parameter for a policy test."""

    def apply(self):
        self.add_variable(ordinary_private_pension_disregard)
