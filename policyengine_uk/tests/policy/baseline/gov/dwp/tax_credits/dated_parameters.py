"""Read an exact date in annual policy tests."""

from policyengine_core.periods import Instant

from policyengine_uk.model_api import GBP, YEAR, BenUnit, Variable


class working_tax_credit_april_6_threshold(Variable):
    value_type = float
    entity = BenUnit
    label = "Working Tax Credit threshold on 6 April"
    definition_period = YEAR
    unit = GBP

    def formula(benunit, period, parameters):
        start = Instant((period.start.year, 4, 6))
        return parameters(start).gov.dwp.tax_credits.means_test.income_threshold
