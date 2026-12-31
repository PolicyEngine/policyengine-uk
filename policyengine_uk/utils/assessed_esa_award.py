"""The weeks of a contributory Employment and Support Allowance award worked
out from entered facts (``esa_contrib_use_assessed_award``)."""

from policyengine_core.model_api import WEEKS_IN_YEAR, min_

from policyengine_uk.utils.supplied_inputs import is_supplied_input


def _entered_for_year(person, fact, period, missing):
    """What was entered for this very year: the facts of an award belong to one
    year (ONE_YEAR_FACTS)."""
    name = f"esa_contrib_assessed_{fact}"
    value = person(name, period)
    if is_supplied_input(person, name, period, value):
        return value
    return person.filled_array(missing)


def assessed_weekly_pension(person, period):
    """The weekly pension of the year, for both the choice of the award and the
    deduction from it: negative where none is entered for this year."""
    return _entered_for_year(person, "weekly_pension", period, missing=-1.0)


def assessed_award_weeks(person, period):
    """Weeks of the award in the support group, in the work-related activity
    group and in the assessment phase: whole weeks, 52 at most between them.

    They are nil for a person who doesn't use the calculation or doesn't meet
    the conditions. A pension that reduces the award to nil leaves them as they
    are: it changes the amount payable, not the entitlement or the decision on
    limited capability for work (Welfare Reform Act 2007 ss. 1(2) and 2(1)(c)).
    """
    if period.start.year < 2015:
        return (person.empty_array(),) * 3

    has_award = person("esa_contrib_use_assessed_award", period) & person(
        "esa_contrib_assessed_conditions_met", period
    )

    if not has_award.any():
        return (person.empty_array(),) * 3

    support, work, assessment = (
        _entered_for_year(person, f"{phase}_weeks", period, missing=0)
        for phase in ("support_group", "work_related_group", "assessment_phase")
    )
    # Only one main-phase group can follow assessment. Extra weeks in
    # the final phase are clipped, never reassigned between groups.
    one_group = ((support > 0) & (work == 0)) | ((work > 0) & (support == 0))
    main = support + work
    full = ((support == 0) & (work == 0) & (assessment >= WEEKS_IN_YEAR)) | (
        one_group
        & (
            ((assessment == 0) & (main >= WEEKS_IN_YEAR))
            | ((assessment == 13) & (main >= WEEKS_IN_YEAR - 13))
        )
    )
    # Universal Credit takes over the decision on capability only from the fourth
    # monthly assessment period (SI 2013/381 reg 35(9)(a), UC Regs 2013 reg 28).
    # The health elements, the work allowance and the benefit cap exemption then
    # start part-way through the year, and the model works them out for whole
    # years. They belong to the couple, so both partners keep their reports.
    starts_during_year = person.benunit("claims_universal_credit", period) & (
        person.benunit.any(has_award & full & (assessment > 0))
    )
    # A single rate cannot displace a report covering a birthday, a
    # pension change, or the 2017 transition and savings provisions.
    age = person("age", period)
    weekly = assessed_weekly_pension(person, period)
    annual = person("private_pension_income", period)
    in_hospital = person(
        "would_receive_aa_or_dla_care_but_for_hospital_stay", period
    ) | person(
        "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay", period
    )
    disregard = person.simulation.tax_benefit_system.parameters(
        period
    ).gov.dwp.ESA.contrib.pension_disregard
    above_limit = annual > WEEKS_IN_YEAR * disregard
    keep_report = (
        # The annual pension cannot tell us the weekly deduction.
        ((weekly < 0) & above_limit)
        | starts_during_year
        # Housing Benefit lacks the components replacing the hospital premium.
        | (in_hospital & ((support > 0) | (period.start.year < 2017)))
        # The model cannot apportion overlapping personal benefits (SI 1979/597 reg 4).
        | (person("widowed_parents_allowance", period) > 0)
        | (person("maternity_allowance", period) > 0)
    )
    ambiguous = (
        ((assessment > 0) & ((age == 24) | (age == 25)))
        | ((work > 0) & (period.start.year >= 2017))
        | (weekly > 0)
        | (annual > 0)
    )
    use = (
        has_award
        & full
        & ~keep_report
        & ~(ambiguous & (person("esa_contrib_reported", period) > 0))
    )
    assessment = min_(assessment, WEEKS_IN_YEAR)
    remaining = WEEKS_IN_YEAR - assessment
    return use * min_(support, remaining), use * min_(work, remaining), use * assessment
