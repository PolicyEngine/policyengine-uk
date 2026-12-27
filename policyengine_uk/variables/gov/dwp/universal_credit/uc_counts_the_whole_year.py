from policyengine_uk.model_api import *
from policyengine_uk.utils.household_subset import _drop, household_subset
from policyengine_uk.utils.uc_award_periods import award_in_each_period
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_oxford_area,
    is_supported_scheme,
)


def reduction_on_one_test_for_the_year(benunit, period, families):
    """The Council Tax Reduction of the homes of ``families`` when everyone there
    has one test for the year, and nil for other homes. It is worked out in a
    branch with that answer as its input, so nothing in it waits on this one."""
    person = benunit.members
    people = person.household.any(benunit.project(families))
    name = "one_test_for_the_year"
    with household_subset(benunit.simulation, name, people) as homes:
        while name in homes.simulation.branches or name == homes.simulation.branch_name:
            name += "_"
        branch = homes.simulation.get_branch(name)
        try:
            members = branch.populations["person"]
            everyone = np.ones(branch.populations["benunit"].count, dtype=bool)
            branch.set_input("uc_counts_the_whole_year", period, everyone)
            reduction = members("is_benunit_head", period) * members.benunit(
                "council_tax_benefit", period
            )
            in_the_home = homes.expand(members.household.sum(reduction))
        finally:
            _drop([(homes.simulation, name)])
    return where(benunit.any(people), benunit.max(in_the_home), 0)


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
        "is also so in a home where a claim could cost a family more than it "
        "brings. That is a family that would lose a Tax-Free Childcare top-up, "
        "unless it has an award of at least that much by the year's own test "
        "and one in each period. And it is a family that the year's own test "
        "leaves without an award, if its awards by period come to less than "
        "the home's Council Tax Reduction for those months, which a claim can "
        "lower."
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
        claims_reduction = (
            (household("council_tax", period) > 0)
            & benunit("council_tax_reduction_claimant_benunit", period)
            & benunit("would_claim_council_tax_reduction", period)
        )
        scheme = parameters(period).gov.local_authorities.oxford.council_tax_reduction
        oxford = (
            claims_reduction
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
        loses_top_up = (months > 0) & (top_up > 0) & ~keeps_the_claim

        kept = in_the_home(carer | mixed_age_couple | oxford | loses_top_up)
        simulated = claims_reduction & is_supported_scheme(
            country, benunit.any(old), area
        )
        first_award = ~kept & (months > 0) & (by_the_year <= 0) & in_the_home(simulated)
        if first_award.any():
            reduction = reduction_on_one_test_for_the_year(benunit, period, first_award)
            could_cost = reduction * months / MONTHS_IN_YEAR
            kept |= in_the_home(first_award & (award < could_cost))
        return kept
