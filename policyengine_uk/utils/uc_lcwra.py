"""UC capability assessment before either partner's carer benefit is awarded."""

from policyengine_uk.utils.supplied_inputs import supplied_input


def assessed_lcwra(person, period):
    """Use ESA history without calculating payable income-related ESA.

    That payment can depend on the carer award. Without a supplied family
    amount, only personal reports and contributory ESA establish ownership.
    """
    disabled = person("is_disabled_for_benefits", period)
    support = supplied_input(person, "esa_includes_support_component", period)
    if support is None:
        # The support component defaults to true for every own ESA award.
        return disabled
    own = supplied_input(person, "has_own_esa_award", period)
    if own is None:
        units = person.simulation.populations["benunit"]
        if supplied_input(units, "esa_income", period) is not None:
            # Let the usual rule attribute an entered family award.
            own = person("has_own_esa_award", period)
        else:
            own = (person("esa_contrib", period) > 0) | (
                person("esa_income_reported", period) > 0
            )
    return disabled & ~(own & ~support)
