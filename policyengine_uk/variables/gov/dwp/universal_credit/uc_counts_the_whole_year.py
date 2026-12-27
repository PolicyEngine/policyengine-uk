from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_award_periods import award_in_each_period
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_oxford_area,
    is_supported_scheme,
)


class uc_counts_the_whole_year(Variable):
    value_type = bool
    entity = BenUnit
    label = "Universal Credit tested on the whole of 2021-22 at once"
    documentation = (
        "Whether the family's income for 2021-22 is tested against the year's "
        "maximum amount, as in other years, and not in each assessment period "
        "(uc_income_reduction). That is so for everyone in a home where the "
        "model can't follow what an award for some months would open or end: "
        "one in which a family's Universal Credit has the carer element, which "
        "ends the severe disability addition or premium of the person cared "
        "for; one with a couple either side of pension age; and one in Oxford "
        "where a working-age family claims Council Tax Reduction, because the "
        "model has the bands of the council's 2025-26 scheme for that year. It "
        "is also so where a claim could cost a family more than it brings: a "
        "family that would lose a Tax-Free Childcare top-up, unless it has an "
        "award of at least that much by the year's own test and one in each "
        "period, and a family that the year's own test leaves without an "
        "award, if its award by period is below the council tax of those "
        "months and somebody in the home claims a Council Tax Reduction that "
        "the model works out."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/5/section/1",
        "https://www.legislation.gov.uk/ukpga/2014/28/section/11",
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/3",
        "https://web.archive.org/web/20211127052706/https://www.oxford.gov.uk/info/20026/housing_benefit_and_council_tax_reduction/438/council_tax_reduction_scheme",
    )

    def formula(benunit, period, parameters):
        periods = award_in_each_period(benunit, period, parameters)
        if periods is None:
            return np.zeros(benunit.count, dtype=bool)
        person, household = benunit.members, benunit.household

        def in_the_home(families):
            return benunit.any(person.household.any(benunit.project(families)))

        claims = benunit("claims_universal_credit", period) & benunit(
            "is_uc_eligible", period
        )
        carer = claims & (benunit("uc_carer_element", period) > 0)
        mixed_age_couple = benunit("is_mixed_age_couple", period)

        old = person("has_attained_state_pension_credit_qualifying_age", period)
        area = household("local_authority", period)
        country = household("country", period)
        council_tax = household("council_tax", period)
        reduced = (
            (council_tax > 0)
            & benunit("council_tax_reduction_claimant_benunit", period)
            & benunit("would_claim_council_tax_reduction", period)
        )
        scheme = parameters(period).gov.local_authorities.oxford.council_tax_reduction
        oxford = (
            reduced
            & is_oxford_area(area, country)
            & benunit.any(person("is_claimant_or_partner", period) & ~old)
            & (not scheme.universal_credit.in_effect)
        )

        months = sum(claims & (award > 0) for _, award in periods)
        award = sum(award for _, award in periods) / 100
        taper = parameters(period).gov.dwp.universal_credit.means_test.reduction_rate
        by_the_year = (
            benunit("uc_maximum_amount", period)
            - taper * benunit("uc_earned_income", period)
            - benunit("uc_unearned_income", period)
        )
        top_up = add(benunit, period, ["tax_free_childcare_without_universal_credit"])
        keeps_the_claim = (by_the_year >= top_up) & (months == MONTHS_IN_YEAR)
        top_up_at_stake = (months > 0) & (top_up > 0) & ~keeps_the_claim

        simulated = reduced & is_supported_scheme(country, benunit.any(old), area)
        reduction_at_stake = (
            (months > 0)
            & (by_the_year <= 0)
            & (award < council_tax * months / MONTHS_IN_YEAR)
            & in_the_home(simulated)
        )
        return in_the_home(
            carer | mixed_age_couple | oxford | top_up_at_stake | reduction_at_stake
        )
