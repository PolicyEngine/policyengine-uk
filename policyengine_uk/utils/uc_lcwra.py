"""UC capability assessment before either partner's carer benefit is awarded."""

from policyengine_uk.utils.assessed_esa_award import assessed_award_weeks
from policyengine_uk.utils.supplied_inputs import supplied_input


def assessed_lcwra(person, period):
    """Use ESA history without calculating payable income-related ESA.

    That payment can depend on the carer award. Without a supplied family
    amount, only personal reports and contributory ESA establish ownership. An
    award worked out from entered facts says which group it is for.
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
        units = person.simulation.populations["benunit"]
        if supplied_input(units, "esa_income", period) is not None:
            # Let the usual rule attribute an entered family award.
            own = person("has_own_esa_award", period)
        else:
            own = (person("esa_contrib", period) > 0) | assessed | income_related
    return (disabled & ~(own & ~support)) | in_support_group
