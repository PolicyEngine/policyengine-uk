"""UC capability assessment before either partner's carer benefit is awarded."""

from policyengine_uk.utils.assessed_esa_award import assessed_award_weeks
from policyengine_uk.utils.supplied_inputs import supplied_input


def assessed_lcwra(person, period):
    """What uc_limited_capability_for_WRA gives, without the awards that can
    depend on who has the carer benefit.

    Only the election between two carers reads it. Whose award an entered
    family amount is (has_own_esa_award) can turn on the couple's work, whose
    earnings test reads the carer benefit. So here an amount entered for the
    family counts for both partners under State Pension age. That matters only
    where one of them is entered without the support component.
    """
    disabled = person("is_disabled_for_benefits", period)
    support_weeks, _, _ = assessed_award_weeks(person, period)
    in_support_group = support_weeks > 0
    assessed = person("has_assessed_esa_contrib_award", period)
    income_related = person("esa_income_reported", period) > 0
    support = supplied_input(person, "esa_includes_support_component", period)
    if support is None:
        # The support component defaults to true for every own ESA award but
        # one whose entered facts place it in another group.
        support = ~assessed | in_support_group | income_related
        if support.all():
            return disabled | in_support_group
    own = supplied_input(person, "has_own_esa_award", period)
    if own is None:
        own = (person("esa_contrib", period) > 0) | assessed | income_related
        units = person.simulation.populations["benunit"]
        family_award = supplied_input(units, "esa_income", period)
        if family_award is not None:
            nobody_reports = ~person.benunit.any(income_related)
            own = own | (
                person.benunit.project(family_award > 0)
                & nobody_reports
                & person("is_claimant_or_partner", period)
                & ~person("is_SP_age", period)
            )
    return (disabled & ~(own & ~support)) | in_support_group
