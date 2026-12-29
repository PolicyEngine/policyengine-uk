"""Schedule 3 decisions for working-age claims in the three London schemes."""

from policyengine_uk.model_api import *
from policyengine_uk.utils.assessed_esa_award import assessed_award_weeks
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._earnings import (
    london_disregard_schemes,
)


def esa_decisions(person, period):
    """A supplied decision stands for assessment completed or an exception.

    Only assume support for current awards without a positive work decision.
    Disability-based UC defaults do not establish a decision. An award worked
    out from entered facts (esa_contrib_use_assessed_award) says which group it
    is for, so one with weeks in the work-related activity group is a work
    decision.

    If anyone supplies esa_includes_support_component, enter it for every
    ESA recipient in the simulation. Omitted values then default to False.
    In 2026 an entry in Camden can cut a Merton recipient’s annual award
    from £846.16 to £93.72. An entry for a worker alone can cut a couple’s
    £593.20 award to zero if the partner’s support component is omitted.
    """

    def entered(name):
        holder = person.get_holder(name)
        return period in holder.get_input_periods(person.simulation.branch_name)

    work_given = entered("uc_limited_capability_for_work")
    wra_given = entered("uc_limited_capability_for_WRA")
    converted = person("has_converted_esa_award", period)
    paid = person("esa_contrib", period) > 0
    current = paid | converted
    _, work_related, _ = assessed_award_weeks(person, period)
    work = (work_given & person("uc_limited_capability_for_work", period)) | (
        paid & (work_related > 0)
    )
    # An input period covers the whole population. Only positive capability
    # decisions distinguish this person from someone with no answer.
    typed = entered("esa_includes_support_component")
    support = (wra_given & person("uc_limited_capability_for_WRA", period)) | (
        current & person("esa_includes_support_component", period) & (typed | ~work)
    )
    return work | support | converted, support


def london_applicant_decisions(benunit, period, parameters):
    """Paragraphs 10(8) and 12(1)(a) refer to the applicant alone."""
    areas, _ = london_disregard_schemes(benunit, period, parameters)
    covered = np.logical_or.reduce(areas)
    if not covered.any():
        return covered, covered
    covered = covered & ~benunit(
        "council_tax_reduction_working_age_has_universal_credit", period
    )
    person = benunit.members
    adult = person("is_council_tax_reduction_applicant_or_partner", period)
    named = adult & person("is_council_tax_reduction_applicant", period)
    fallback = adult & (
        person("is_benunit_head", period) | benunit.project(benunit.sum(adult) == 1)
    )
    applicant = where(
        benunit.project(benunit.any(named)),
        named,
        fallback,
    )
    work, support = esa_decisions(person, period)
    return covered & benunit.any(applicant & work), covered & benunit.any(
        applicant & support
    )
