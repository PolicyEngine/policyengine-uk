from policyengine_uk.model_api import *
from policyengine_uk.utils.childcare import working_parent_term_hours


class is_child_receiving_extended_childcare(Variable):
    value_type = bool
    entity = Person
    label = "child is receiving extended childcare entitlement"
    documentation = (
        "Whether this child gets working parent hours beyond any universal or "
        "targeted hours it gets. A 3- or 4-year-old who gets the universal "
        "hours, in a family using no more than 15 hours a week, is on the "
        "universal entitlement only. Nobody receives it when the family's "
        "extended_childcare_entitlement is zero; a positive family amount "
        "supplied as an input, with no working parent hours calculated for "
        "any child, counts for every qualifying child of an eligible age."
    )
    definition_period = YEAR

    def formula(person, period, parameters):
        # person.benunit projects benefit unit values onto each member, so
        # both family amounts below are already one value per person.
        family_amount = person.benunit("extended_childcare_entitlement", period)

        # Calculated amounts: each child's own working parent hours.
        child_amount = person("extended_childcare_entitlement_per_child", period)
        calculated_family_amount = person.benunit.sum(child_amount)

        # A supplied family amount that no child's calculated hours account
        # for: attribute it to every qualifying child with hours at its age in
        # at least one of the year's terms.
        qualifying_child = person(
            "extended_childcare_entitlement_qualifying_child", period
        ) & np.logical_or.reduce(
            [
                hours > 0
                for hours in working_parent_term_hours(person, period, parameters)
            ]
        )
        supplied_only = calculated_family_amount <= 0

        return (family_amount > 0) & (
            (child_amount > 0) | (supplied_only & qualifying_child)
        )
