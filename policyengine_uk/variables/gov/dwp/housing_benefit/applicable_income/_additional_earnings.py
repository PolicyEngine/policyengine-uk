from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.childcare._relevant_childcare import (
    hb_childcare_assessment_date,
    hb_work_interruption_in_progress,
)


def remunerative_work_hours(benunit, period):
    """Read usual paid hours outside the statutory work interruptions."""
    person = benunit.members
    date = benunit.project(hb_childcare_assessment_date(benunit, period))
    interruption = person("housing_benefit_childcare_work_interruption", period)
    start = person("housing_benefit_childcare_work_interruption_start", period)
    absent = (interruption != interruption.possible_values.NONE) & (
        (start == 0) | hb_work_interruption_in_progress(person, period, date)
    )
    return where(absent, 0, person("weekly_hours", period))


def wtc_30_hour_element_applies(benunit, period, parameters, member, couple):
    """Apply WTC regulation 20(1)(c) during the currency of tax credits."""
    p = parameters(period).gov.dwp.tax_credits
    if not p.active:
        return benunit.empty_array().astype(bool)

    hours = benunit.members("weekly_hours", period)
    thresholds = p.working_tax_credit.min_hours
    individual_hours = benunit.any(member & (hours >= thresholds.default))
    combined_hours = (
        couple
        & benunit(
            "is_responsible_for_child_or_qualifying_young_person_for_child_tax_credit",
            period,
        )
        & benunit.any(member & (hours >= thresholds.lower))
        & (benunit.sum(hours * member) >= thresholds.default)
    )
    has_element_or_award = (benunit("WTC_worker_element", period) > 0) | (
        benunit("working_tax_credit", period) > 0
    )
    return (individual_hours | combined_hours) & has_element_or_award
