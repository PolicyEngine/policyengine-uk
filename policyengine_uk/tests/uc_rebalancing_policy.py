from policyengine_core.reforms import Reform

from policyengine_uk.model_api import BenUnit, GBP, MONTHS_IN_YEAR, Variable, YEAR
from policyengine_uk.scenarios.uc_reform import (
    _protected_existing_health_element_monthly,
)


class uc_protected_lcwra_rate_for_test(Variable):
    value_type = float
    entity = BenUnit
    label = "Annual protected Universal Credit LCWRA rate"
    definition_period = YEAR
    unit = GBP

    def formula(benunit, period):
        # The Core YAML runner builds a simulation without the UK scenario.
        amount = _protected_existing_health_element_monthly(
            benunit.simulation, period.start.year
        )
        return benunit.filled_array(amount * MONTHS_IN_YEAR)


class ProtectedLcwraRateTest(Reform):
    def apply(self):
        self.add_variable(uc_protected_lcwra_rate_for_test)
