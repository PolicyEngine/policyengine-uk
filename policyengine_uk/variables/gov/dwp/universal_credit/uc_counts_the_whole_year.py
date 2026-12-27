from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_award_periods import (
    ends_a_reduction_the_model_cannot_replace,
    has_a_reduction_of_another_years_scheme,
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
        "benefits and non-dependants, which could only make it lower. It is also "
        "so for everyone in a home in Oxford where a working-age family claims "
        "Council Tax Reduction: the model has the bands of the council's 2025-26 "
        "scheme for that year, far above those of 2021-22, and they would follow "
        "each month's award."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/3",
        "https://web.archive.org/web/20211127052706/https://www.oxford.gov.uk/info/20026/housing_benefit_and_council_tax_reduction/438/council_tax_reduction_scheme",
    )

    def formula(benunit, period, parameters):
        periods = tested_period_by_period(benunit, period, parameters)
        if periods is None:
            return np.zeros(benunit.count, dtype=bool)
        return has_a_reduction_of_another_years_scheme(
            benunit, period, parameters
        ) | ends_a_reduction_the_model_cannot_replace(
            benunit, period, [award > 0 for _, award in periods]
        )
