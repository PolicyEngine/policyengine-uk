from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_award_periods import (
    ends_a_reduction_the_model_cannot_replace,
)
from policyengine_uk.variables.gov.dwp.universal_credit.income.uc_income_reduction import (
    tested_period_by_period,
)


class uc_counts_the_whole_year(Variable):
    value_type = bool
    entity = BenUnit
    label = "Universal Credit tested on the whole of 2021-22 at once"
    documentation = (
        "Whether the family's income for 2021-22 is tested against the year's "
        "maximum amount, as in other years, and not in each assessment period. "
        "That is so for a couple in England with one partner over pension age, "
        "if an award for some months would end their pension-age Council Tax "
        "Reduction and the model neither simulates their council's working-age "
        "scheme nor has a reported reduction for them. What they would get in "
        "those months isn't known. Whether there is a reduction to end is worked "
        "out on the couple's own pay and pensions, without the home's other "
        "benefits and non-dependants, which could only make it lower."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2012/2885/regulation/3"

    def formula(benunit, period, parameters):
        periods = tested_period_by_period(benunit, period, parameters)
        if periods is None:
            return np.zeros(benunit.count, dtype=bool)
        return ends_a_reduction_the_model_cannot_replace(
            benunit, period, [award > 0 for _, award in periods]
        )
