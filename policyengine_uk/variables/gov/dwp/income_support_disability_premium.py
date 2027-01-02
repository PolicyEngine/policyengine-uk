from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.income_support_counts_untaxed_benefits import (
    counts_sda_and_iidb,
)


class income_support_disability_premium(Variable):
    value_type = float
    entity = BenUnit
    label = "Income Support disability premium"
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2/paragraph/12"

    def formula(benunit, period, parameters):
        shared = benunit("disability_premium", period)
        qualifies = benunit("income_support_qualifying_disability", period)
        rates = parameters(period).gov.dwp.disability_premia
        weekly = where(
            benunit("is_single", period),
            rates.disability_single,
            rates.disability_couple,
        )
        # An older partner alone can generate the shared premium even
        # when the younger adult has no qualifying disability.
        amount = where(shared == 0, weekly * WEEKS_IN_YEAR, shared)
        return where(
            counts_sda_and_iidb(benunit, period),
            where(qualifies, amount, 0),
            shared,
        )
