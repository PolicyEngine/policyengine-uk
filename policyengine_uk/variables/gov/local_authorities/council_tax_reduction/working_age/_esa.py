"""Schedule 3 decisions for working-age claims in the three London schemes."""

from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._earnings import (
    london_disregard_schemes,
)


def esa_decisions(person, period):
    """A supplied decision stands for assessment completed or an exception.

    Neither the default support assumption nor disability-based UC defaults
    establish a decision. A current award explicitly including support is
    evidence unless superseded by a work-only decision.
    """

    def supplied(name):
        holder = person.get_holder(name)
        if period in holder.get_input_periods(person.simulation.branch_name):
            return person(name, period)
        return person.empty_array().astype(bool)

    work = supplied("uc_limited_capability_for_work")
    support = supplied("uc_limited_capability_for_WRA")
    converted = person("has_converted_esa_award", period)
    current = (person("esa_contrib", period) > 0) | converted
    support = support | (current & supplied("esa_includes_support_component") & ~work)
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


def kingston_esa_rates(benunit, period, parameters):
    areas, _ = london_disregard_schemes(benunit, period, parameters)
    rates = parameters(
        period
    ).gov.local_authorities.kingston_upon_thames.council_tax_reduction.working_age.esa_component
    return areas[2], rates
