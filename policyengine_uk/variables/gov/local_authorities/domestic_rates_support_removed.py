from policyengine_uk.model_api import *
from policyengine_uk.variables.household.income.pays_rent_to_householder import (
    household_total_over_families,
)


class domestic_rates_support_removed(Variable):
    value_type = float
    entity = BenUnit
    label = "Reported support removed with Northern Ireland domestic rates"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Northern Ireland reports under Council Tax Benefit cover rates up to "
        "the bill. If several families report more in total, apportion the "
        "bill in proportion to their reports and retain the excess."
    )

    def formula(benunit, period, parameters):
        if not parameters(period).gov.contrib.abolish_domestic_rates:
            return benunit.empty_array()
        country = benunit.household("country", period)
        bill = max_(benunit.household("domestic_rates", period), 0)
        reported = max_(benunit("council_tax_benefit_reported", period), 0)
        total = household_total_over_families(benunit, reported, reported > 0)
        return where(
            country == country.possible_values.NORTHERN_IRELAND,
            reported * min_(1, bill / where(total > 0, total, 1)),
            0,
        )
