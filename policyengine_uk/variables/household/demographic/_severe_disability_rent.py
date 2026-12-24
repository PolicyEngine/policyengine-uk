from policyengine_uk.model_api import where
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    outside_joint_occupiers,
    rent_shared_with_another_family,
)
from policyengine_uk.variables.household.demographic.has_non_dependant_for_severe_disability_premium import (
    severe_disability_non_dependant,
)
from policyengine_uk.variables.household.income._householder_rent import (
    close_relative_of_householder,
)


def commercial_households(benunit, period, payer):
    """Identify the receiving claim and the people it can disregard."""
    person = benunit.members
    head = person("is_resolved_household_head", period)
    receives = benunit.any(head & person("is_claimant_or_partner", period))
    # A payer in the head's unit cannot exempt the whole of that unit.
    other_unit = ~person.benunit("benunit_contains_household_head", period)
    lodgers = payer | (
        other_unit
        & person.benunit.any(payer)
        & ~close_relative_of_householder(person, period)
    )
    return receives, lodgers


def premium_after_rent_test(benunit, period, parameters, payer):
    """Apply residence and payment exclusions together, relative to each claim."""
    person = benunit.members
    receives, lodgers = commercial_households(benunit, period, payer)
    pays = benunit.any(payer & person("is_claimant_or_partner", period))
    head_family = benunit("benunit_contains_household_head", period)
    landlord = benunit.project(head_family)
    sharer = ~head_family & benunit("liable_for_share_of_household_rent", period)
    residence = benunit("non_dependant_normally_resides_with", period)
    values = residence.possible_values
    outside = outside_joint_occupiers(benunit, period)
    head_only = outside & benunit.project(residence == values.HOUSEHOLD_HEAD_FAMILY)
    others_only = outside & benunit.project(
        rent_shared_with_another_family(benunit, period)
        & (residence == values.OTHER_JOINT_OCCUPIERS)
    )

    def blocked(excluded):
        return severe_disability_non_dependant(
            benunit, period, parameters, excluded=excluded
        )

    # Only the head or their partner receives the rent. A joint tenant
    # can separately pay for a room and live with a different set of people.
    head_exclusions = others_only | (
        person.household.any(benunit.project(receives)) & lodgers
    )
    blocker = where(
        head_family,
        blocked(head_exclusions),
        where(
            sharer,
            where(pays, blocked(landlord | head_only), blocked(head_only)),
            where(
                pays,
                blocked(landlord),
                benunit("has_non_dependant_for_severe_disability_premium", period),
            ),
        ),
    )
    return (
        benunit("severe_disability_premium_before_non_dependant_test", period)
        * ~blocker
    )
