"""Working-age HB: SI 2006/213 Sch 3 paras 13(9), 21-26 and Sch 4
paras 3 and 17. In Northern Ireland see SR 2006/405 Schs 4 and 5.
"""

from policyengine_core.model_api import WEEKS_IN_YEAR, where

from policyengine_uk.utils.assessed_esa_award import assessed_award_weeks


def main_phase_weeks(benunit, period):
    """Person weeks, so the 16-hour test can select the same worker.

    Use actual post-assessment weeks for calculated awards. For reports the
    model knows only whether the award included support, not when it began.
    Absence of support alone cannot distinguish assessment from the work group.
    """
    person = benunit.members
    support, work, assessment = assessed_award_weeks(person, period)
    assessed = support + work + assessment > 0
    own = person("has_own_esa_award", period)
    reported = person("esa_includes_support_component", period) & own
    member = person("is_claimant_or_partner", period)
    # Sch 3 paras 1A and 21–25. Only the claimant's report is confirmed
    # by the main-phase input. Keep actual group weeks for assessed awards.
    named = member & person("is_housing_benefit_claimant", period)
    claimant = named | ~benunit.project(benunit.any(named))
    confirmed = (
        claimant
        & own
        & ~reported
        & person.benunit("housing_benefit_has_main_phase_esa", period)
    )
    return (
        member * where(assessed, support, reported * WEEKS_IN_YEAR),
        member * where(assessed, work, confirmed * WEEKS_IN_YEAR),
    )


def excluded_premium(benunit, period):
    """Remove only the shared premium actually awarded, once. The hospital
    premium already applies paragraph 13(9) itself."""
    return benunit("disability_premium", period) * benunit(
        "housing_benefit_claimant_has_limited_capability_for_work", period
    )


def has_disability_premium(benunit, period):
    return (
        benunit("disability_premium", period) > excluded_premium(benunit, period)
    ) | (benunit("housing_benefit_hospital_disability_premium", period) > 0)


def _support_claim(benunit, period, parameters, extra_disregard):
    """What a claim through the support award and the other claim are worth
    beside the shared premiums, and whether the first one is made.

    The component can come from either member, but a claimant entitled to the
    ordinary premium gets none (Sch 3 para 22(1)). Only the claimant's own
    support weeks bring the enhanced premium (paras 6 and 15(1)(a)), and that
    claimant has no ordinary premium (para 13(9)). So the choice is between
    the ordinary premium alone and the component with any enhanced premium.
    In Northern Ireland see SR 2006/405 Sch 4.

    One member claims for a couple (reg 82(1)). ``extra_disregard`` is the
    additional earnings disregard that only the ordinary premium's claim
    brings. It counts here, so that no couple gets the best of both claims.
    """
    person = benunit.members
    support, _ = main_phase_weeks(benunit, period)
    member = person("is_claimant_or_partner", period)
    named = member & person("is_housing_benefit_claimant", period)
    candidate = where(benunit.project(benunit.any(named)), named, member)
    weeks = benunit.max(candidate * support)
    dwp = parameters(period).gov.dwp
    rates = dwp.disability_premia
    couple = benunit("is_couple", period)
    enhanced = weeks * where(couple, rates.enhanced_couple, rates.enhanced_single)
    # An existing award through a disability benefit covers all 52 weeks.
    extra = where(benunit("enhanced_disability_premium", period) > 0, 0, enhanced)

    component = benunit.max(support) * dwp.housing_benefit.support_component

    included = benunit("disability_premium", period) + benunit(
        "housing_benefit_hospital_disability_premium", period
    )
    excluded = benunit(
        "housing_benefit_claimant_has_limited_capability_for_work", period
    )
    # With a named claimant on support the ordinary route is unavailable.
    # Without a name, take the better of the two.
    ordinary = where(excluded | (benunit.any(named) & (weeks > 0)), 0, included)
    unnamed = ~benunit.any(named) & (weeks > 0) & ~excluded
    on_support = component + extra > ordinary + unnamed * extra_disregard
    return component + extra, ordinary, included, on_support, unnamed


def claims_on_support(benunit, period, parameters, extra_disregard):
    """Whether a couple that names no claimant claims through its support award."""
    *_, on_support, unnamed = _support_claim(
        benunit, period, parameters, extra_disregard
    )
    return on_support & unnamed


def support_group_adjustment(benunit, period, parameters, extra_disregard):
    """What an award with support adds beside the shared premiums."""
    with_support, ordinary, included, on_support, _ = _support_claim(
        benunit, period, parameters, extra_disregard
    )
    return where(on_support, with_support, ordinary) - included
