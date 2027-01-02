"""Working-age HB: SI 2006/213 Sch 3 paras 13(9), 21-26 and Sch 4
paras 3 and 17. In Northern Ireland see SR 2006/405 Schs 4 and 5.
"""

import numpy as np
from policyengine_core.model_api import WEEKS_IN_YEAR, max_, min_, where

from policyengine_uk.utils.assessed_esa_award import assessed_award_weeks
from policyengine_uk.utils.state_pension import explicitly_false_rows
from policyengine_uk.utils.supplied_inputs import supplied_input
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_claimant_has_limited_capability_for_work import (
    entered_uc_decision,
    has_hb_child,
    hb_claimant_limited_capability,
)


def main_phase_weeks(benunit, period, personal=False):
    """Person weeks, so the 16-hour test can select the same worker.

    An entered main phase whose award has ended belongs to the claimant. With
    ``personal``, a couple that names no claimant gets no weeks from it.

    Use actual post-assessment weeks for calculated awards. For reports the
    model knows only whether the award included support, not when it began.
    Absence of support alone cannot distinguish assessment from the work group.
    """
    person = benunit.members
    support, work, assessment = assessed_award_weeks(person, period)
    assessed = support + work + assessment > 0
    own = person("has_own_esa_award", period)
    member = person("is_claimant_or_partner", period)
    # Sch 3 paras 1A and 21–25. Only the claimant's report is confirmed
    # by the main-phase input. Keep actual group weeks for assessed awards.
    named = member & person("is_housing_benefit_claimant", period)
    names_claimant = benunit.project(benunit.any(named))
    claimant = named | ~names_claimant
    entered = person.benunit("housing_benefit_has_main_phase_esa", period)
    # Paras 21(2) and 21A: a component outlasts the claimant's award. Where
    # nobody is named, either partner's award could be the claimant's.
    anybody = benunit.project(benunit.any(member & own))
    ended = claimant & entered & ~where(names_claimant, own, anybody)
    if personal:
        ended = ended & (named | ~benunit.project(benunit("is_couple", period)))
    reported = person("esa_includes_support_component", period) & (own | ended)
    # The work-related component ended for new claims in April 2017.
    still_paid = ended & (period.start.year <= 2017)
    confirmed = claimant & entered & ~reported & (own | still_paid)
    return (
        member * where(assessed, support, reported * WEEKS_IN_YEAR),
        member * where(assessed, work, confirmed * WEEKS_IN_YEAR),
    )


def continuing_claim(benunit, period, member):
    """Sch 3 para 21(2). Either adult can supply each condition."""
    person = benunit.members
    return (
        ~benunit.any(member & person("has_own_esa_award", period))
        & benunit.any(member & person("had_main_phase_esa_claim", period))
        & benunit.any(
            member & person("receives_limited_capability_for_work_credits", period)
        )
    )


def component_weeks(benunit, period, personal=False):
    support, work = main_phase_weeks(benunit, period, personal)
    if period.start.year < 2017:
        # Paras 21–23. A work-only decision can continue the work group.
        # A named claimant's own group takes priority in paragraph 22(2).
        person = benunit.members
        member = person("is_claimant_or_partner", period)
        decision = member & entered_uc_decision(person, period)
        if decision.any():
            continuing = benunit.project(continuing_claim(benunit, period, member))
            activity = supplied_input(person, "uc_limited_capability_for_WRA", period)
            work_only = decision if activity is None else decision & ~activity
            work = where(continuing & work_only & (support == 0), WEEKS_IN_YEAR, work)
    return support, work


def excluded_premium(benunit, period):
    """Remove only the shared premium actually awarded, once. The hospital
    premium already applies paragraph 13(9) itself."""
    return benunit("disability_premium", period) * hb_claimant_limited_capability(
        benunit, period
    )


def has_disability_premium(benunit, period):
    return (
        benunit("disability_premium", period) > excluded_premium(benunit, period)
    ) | (benunit("housing_benefit_hospital_disability_premium", period) > 0)


def support_component_weeks(benunit, period, support, work):
    """Weeks of the support component (Sch 3 paras 21(1) and 24).

    Either adult can have the award. Limit an entered decision to that
    person's own assessed support weeks and the family's main-phase weeks.
    """
    person = benunit.members
    weeks = benunit.max(support)
    activity = supplied_input(person, "uc_limited_capability_for_WRA", period)
    if activity is None:
        return weeks
    member = person("is_claimant_or_partner", period)
    decided = member & activity
    if not decided.any():
        return weeks
    own_support, own_work, assessment = assessed_award_weeks(person, period)
    assessed = own_support + own_work + assessment > 0
    duration = where(assessed, own_support, WEEKS_IN_YEAR)
    extra = min_(benunit.max(decided * duration), benunit.max(support + work))
    # Sch 3 para 22(2) in 2015–16 and 2016–17 gives the claimant priority: a
    # claimant in the work-related group keeps that component.
    own_component = np.zeros(benunit.count, dtype=bool)
    if period.start.year < 2017:
        named = member & person("is_housing_benefit_claimant", period)
        own_component = benunit.any(named & (work > 0) & ~decided)
        extra = where(own_component, 0, extra)
    # Para 21(2) replaces entitlement, but still requires a claim. Para 21
    # asks for the claim, the decision and the credits of either adult, so
    # they needn't all be one person's.
    continuing = benunit.any(decided) & continuing_claim(benunit, period, member)
    return where(continuing & ~own_component, WEEKS_IN_YEAR, max_(weeks, extra))


def support_group_adjustment(benunit, period, parameters, support, work):
    """Choose the higher applicable amount where either member can claim.

    The component can come from either member, but a claimant entitled to the
    ordinary premium gets none (Sch 3 para 22(1)). The claimant's own support
    weeks or an entered LCWRA decision bring the enhanced premium (paras 6
    and 15(1)(a)). A decision alone gives no ESA component. For the enhanced
    premium an entered decision counts for the whole year, except
    where the same person's assessed award goes from the assessment phase to the
    support group: then it counts for the support weeks.
    In Northern Ireland see SR 2006/405 Sch 4.
    """
    person = benunit.members
    member = person("is_claimant_or_partner", period)
    named = member & person("is_housing_benefit_claimant", period)
    candidate = where(benunit.project(benunit.any(named)), named, member)
    weeks = benunit.max(candidate * support)
    dwp = parameters(period).gov.dwp
    rates = dwp.disability_premia
    couple = benunit("is_couple", period)
    # Limited capability for work is enough for paragraph 13(9). Paragraph
    # 15(1)(a) needs the decision on work-related activity as well. Respect
    # an explicit family no through the ordinary premium exclusion.
    excluded = hb_claimant_limited_capability(benunit, period)
    capability = "housing_benefit_claimant_has_limited_capability_for_work"
    # A couple that names nobody gets the higher of the two members' claims:
    # one may lose the ordinary premium and gain the enhanced one while the
    # other keeps the ordinary premium. A family answer settles the choice.
    declined = explicitly_false_rows(benunit, capability, period)
    unnamed = couple & ~benunit.any(named) & ~excluded
    open_choice = unnamed & ~declined
    activity = supplied_input(person, "uc_limited_capability_for_WRA", period)
    if activity is not None:
        open_choice |= (
            benunit.any(member & activity)
            & has_hb_child(benunit, period)
            & ~declined
            & ~excluded
        )
        own_support, _, assessment = assessed_award_weeks(person, period)
        dated = (own_support > 0) & (assessment > 0)
        decided = candidate * activity * where(dated, own_support, WEEKS_IN_YEAR)
        weeks = where(excluded | open_choice, max_(weeks, benunit.max(decided)), weeks)
    enhanced = weeks * where(couple, rates.enhanced_couple, rates.enhanced_single)
    # An existing award through a disability benefit covers all 52 weeks.
    extra = where(benunit("enhanced_disability_premium", period) > 0, 0, enhanced)

    component_weeks = support_component_weeks(benunit, period, support, work)
    component = component_weeks * dwp.housing_benefit.support_component

    included = benunit("disability_premium", period) + benunit(
        "housing_benefit_hospital_disability_premium", period
    )
    # An explicit no identifies the non-support claimant even without a
    # name. A partner's component can still count if no premium is due.
    other_claimant = unnamed & declined
    ordinary = where(
        excluded | (benunit.any(named) & (weeks > 0) & ~open_choice), 0, included
    )
    through_support = component + where(other_claimant, 0, extra)
    take_ordinary = (ordinary > 0) & (
        other_claimant | (weeks == 0) | (ordinary >= through_support)
    )
    adjustment = where(
        component_weeks > 0,
        where(take_ordinary, ordinary, through_support) - included,
        where(
            open_choice,
            max_(extra - included, 0),
            extra - benunit("disability_premium", period) * excluded,
        ),
    )
    return adjustment, where(take_ordinary, 0, component_weeks)


def earnings_component_weeks(benunit, period, parameters, personal=False):
    """Sch 4 paras 3 and 17. Return weeks per person for the hours test."""
    support, work = component_weeks(benunit, period, personal=personal)
    weeks = support + work
    person = benunit.members
    decision = entered_uc_decision(person, period)
    if not decision.any():
        return weeks
    _, included = support_group_adjustment(benunit, period, parameters, support, work)
    # A couple's worker needs their own decision for paragraph 17(2)(b)(v).
    # For paragraph 3 the caller takes the maximum over both partners.
    if personal and period.start.year >= 2017:
        # Only the decision on work-related activity meets paragraph 24, and
        # only an ESA award puts somebody in the work-related activity group.
        activity = supplied_input(person, "uc_limited_capability_for_WRA", period)
        decision = np.zeros_like(decision) if activity is None else activity
    member = person("is_claimant_or_partner", period)
    return max_(weeks, member * decision * benunit.project(included))
