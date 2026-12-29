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
