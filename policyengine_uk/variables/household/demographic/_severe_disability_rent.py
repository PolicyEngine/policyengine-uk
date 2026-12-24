from policyengine_uk.model_api import max_, where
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

FIRST_PREMIUM_RATE_YEAR = 2015


def blocked_after_rent_rules(benunit, period, blocks, payer, *, payers_household):
    """Whether a resident bars the premium once the rent rules leave people out.

    ``blocks`` takes the people to leave out and returns whether anyone else
    bars the premium. ``payer`` marks the people who pay the household head
    rent on terms the programme accepts. ``payers_household`` also leaves out
    the other people in a payer's benefit unit, for the head's claim.
    """
    person = benunit.members
    residence = benunit("non_dependant_normally_resides_with", period)
    values = residence.possible_values
    outside = outside_joint_occupiers(benunit, period)
    head_only = outside & benunit.project(residence == values.HOUSEHOLD_HEAD_FAMILY)
    sharers_only = (
        outside
        & benunit.project(rent_shared_with_another_family(benunit, period))
        & benunit.project(residence == values.OTHER_JOINT_OCCUPIERS)
    )
    nobody = payer & False
    blocked = blocks(nobody)
    if not (payer | head_only | sharers_only).any():
        return blocked
    head = person("is_resolved_household_head", period)
    couple = person("is_claimant_or_partner", period)
    head_family = benunit("benunit_contains_household_head", period)
    head_unit = benunit.project(head_family)
    lodgers = payer
    if payers_household:
        lodgers = payer | (
            ~head_unit
            & person.benunit.any(payer)
            & ~close_relative_of_householder(person, period)
        )
    # Rent paid to the head leaves the payer out for the head's claim only.
    receives = person.household.any(couple & head)
    pays = benunit.any(couple & payer)
    sharer = benunit("liable_for_share_of_household_rent", period) & ~head_family
    # A lodger's claim leaves out the landlord's household. Another lodger who
    # pays the same landlord doesn't reside with them, because each is
    # separately liable to the landlord.
    landlord = head_unit | payer
    for applies, excluded in (
        (head_family, sharers_only | (receives & lodgers)),
        (pays & ~head_family & ~sharer, landlord),
        (sharer & ~pays, head_only),
        (sharer & pays, landlord | head_only),
    ):
        if applies.any() and excluded.any():
            blocked = where(applies, blocks(excluded), blocked)
    return blocked


def premium_after_rent_rules(benunit, period, parameters, payer, *, payers_household):
    """The shared premium, plus the premium that only the rent rules allow.

    Leaving people out can only lift the bar, so the result is never less than
    the shared premium, including one supplied as an input. The rates start in
    2015-16, so in an earlier year only a supplied premium can count.
    """
    shared = benunit("severe_disability_premium", period)
    if period.start.year < FIRST_PREMIUM_RATE_YEAR:
        return shared

    def blocks(excluded):
        return severe_disability_non_dependant(
            benunit, period, parameters, excluded=excluded
        )

    lifted = blocks(payer & False) & ~blocked_after_rent_rules(
        benunit, period, blocks, payer, payers_household=payers_household
    )
    before_test = benunit("severe_disability_premium_before_non_dependant_test", period)
    return where(lifted, max_(shared, before_test), shared)
