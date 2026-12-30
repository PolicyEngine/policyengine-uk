"""Schedule 3 decisions for working-age claims in the three London schemes."""

from policyengine_uk.model_api import *
from policyengine_uk.utils.unrelated_inputs import entered_in_period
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

    Within a household, an explicit support decision still leaves omitted
    recipients with False. Enter the decision for every recipient there.
    """

    def entered(name):
        return entered_in_period(person, name, period)

    work_given = entered("uc_limited_capability_for_work")
    wra_given = entered("uc_limited_capability_for_WRA")
    converted = person("has_converted_esa_award", period)
    paid = person("esa_contrib", period) > 0
    current = paid | converted
    _, work_related, _ = assessed_award_weeks(person, period)
    work = (work_given & person("uc_limited_capability_for_work", period)) | (
        paid & (work_related > 0)
    )
    # An input covers its household. Only positive capability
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
