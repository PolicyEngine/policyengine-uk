from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_newham_working_age,
)


class newham_council_tax_reduction_child_enhanced_disability_premium(Variable):
    value_type = float
    entity = BenUnit
    label = "Newham Council Tax Reduction child enhanced disability premium"
    documentation = (
        "Newham adds the Housing Benefit enhanced disabled-child premium for "
        "each child or young person in the applicant's family who meets its "
        "working-age scheme's qualifying condition. The model applies the "
        "rule from 1 April 2022 under Schedule 3 paragraphs 12 and 17(5)(a)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.newham.gov.uk/downloads/file/3012/council-tax-reduction-scheme-2021-22-12-3-21",
        "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/part/4",
    )

    def formula_2022(benunit, period, parameters):
        household = benunit.household
        working_age = is_newham_working_age(
            household("local_authority", period),
            household("country", period),
            benunit("council_tax_reduction_pensioner", period),
        )
        person = benunit.members
        qualifying_children = benunit.sum(
            person("is_child_or_young_person_for_council_tax_reduction", period)
            & person(
                "meets_council_tax_reduction_enhanced_disability_premium_condition",
                period,
            )
        )
        weekly_rate = parameters(
            period
        ).gov.dwp.housing_benefit.premiums.enhanced_disabled_child
        return working_age * qualifying_children * weekly_rate * WEEKS_IN_YEAR
