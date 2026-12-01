from policyengine_uk.model_api import *


def pensioner_esa_earnings_disregard_qualifies(
    person, period, new_style_exception=True
):
    """The ESA limbs shared by the three pensioner CTR schedules and both HB schedules."""
    capability = person("esa_has_limited_capability_for_work", period) | person(
        "esa_has_limited_capability_for_work_related_activity", period
    )
    assessed = (
        person("esa_assessment_phase_ended", period)
        | person("esa_assessment_phase_exception_applies", period)
        | (
            new_style_exception
            & person("esa_new_style_assessment_phase_exception_applies", period)
        )
    )
    return person("esa_in_receipt_of_main_phase", period) | (capability & assessed)


def meets_additional_earnings_disregard_hours(
    benunit, period, p, eligible_members, qualifying_disability, family_with_child
):
    person = benunit.members
    hours = person("weekly_hours", period)
    works_full_hours = eligible_members & (hours >= p.worker_hours)
    works_lower_hours = eligible_members & (hours >= p.worker_hours_lower)
    aged_worker = benunit.any(
        works_full_hours & (person("age", period) >= p.worker_age)
    )
    family_worker = family_with_child & benunit.any(works_lower_hours)
    disabled_worker = benunit.any(works_lower_hours & qualifying_disability)
    return aged_worker | family_worker | disabled_worker
