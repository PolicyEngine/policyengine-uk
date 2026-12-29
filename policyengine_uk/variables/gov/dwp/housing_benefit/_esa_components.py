"""Working-age HB: SI 2006/213 Sch 3 paras 13(9), 21-26 and Sch 4
paras 3 and 17. In Northern Ireland see SR 2006/405 Schs 4 and 5.
"""

from policyengine_core.model_api import WEEKS_IN_YEAR, max_, where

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
    reported = person("esa_includes_support_component", period) & person(
        "has_own_esa_award", period
    )
    member = person("is_claimant_or_partner", period)
    return member * where(assessed, support, reported * WEEKS_IN_YEAR), member * work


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


def support_premium_adjustment(benunit, period, parameters, support):
    """Compare whole claimant choices, keeping the shared premiums intact.

    The support component can come from either member. Only the claimant's
    own support weeks bring the extra premium (Sch 3 paras 6 and 15(1)(a);
    NI Sch 4). That claimant cannot also bring the ordinary premium.
    """
    person = benunit.members
    member = person("is_claimant_or_partner", period)
    named = member & person("is_housing_benefit_claimant", period)
    candidate = where(benunit.project(benunit.any(named)), named, member)
    weeks = benunit.max(candidate * support)
    rates = parameters(period).gov.dwp.disability_premia
    couple = benunit("is_couple", period)
    enhanced = weeks * where(couple, rates.enhanced_couple, rates.enhanced_single)
    # An existing award through a disability benefit covers all 52 weeks.
    extra = where(benunit("enhanced_disability_premium", period) > 0, 0, enhanced)

    included = benunit("disability_premium", period) + benunit(
        "housing_benefit_hospital_disability_premium", period
    )
    # The shared calculation does not yet recognise PIP mobility on its
    # own. Count it for the other claimant in a support couple, once.
    mobility = benunit.any(member & (person("pip_m", period) > 0))
    ordinary = where(
        couple & mobility & (included == 0),
        rates.disability_couple * WEEKS_IN_YEAR,
        included,
    )
    excluded = benunit(
        "housing_benefit_claimant_has_limited_capability_for_work", period
    )
    # With a named claimant on support the ordinary route is unavailable.
    # Without a name, compare the two alternatives instead of adding them.
    ordinary = where(excluded | (benunit.any(named) & (weeks > 0)), 0, ordinary)
    return max_(ordinary, extra) - included
