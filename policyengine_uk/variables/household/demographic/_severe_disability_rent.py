from policyengine_uk.model_api import max_, where
from policyengine_uk.utils.partly_entered_inputs import rows_entered, switched_off
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    outside_joint_occupiers,
    rent_shared_with_another_family,
)
from policyengine_uk.variables.household.demographic.has_non_dependant_for_severe_disability_premium import (
    severe_disability_non_dependant,
)
from policyengine_uk.variables.household.income._householder_rent import (
    close_relative_of_householder,
    commercial_agreement,
    householder_is_childs_parent,
)
from policyengine_uk.variables.household.income.pays_rent_to_householder import (
    liable_in_own_right,
)

FIRST_PREMIUM_RATE_YEAR = 2015


def rent_payers(person, period):
    """Who owes the household head rent, as entered or worked out.

    First settle each person: an entry stands for the person it was given
    for, and everyone else's own payments decide. Then a claimant or partner
    shares the other's liability (HB reg 8(1)(b)), however it was given.
    Nobody in the head's own family gains a liability that way.
    """
    name = "pays_rent_to_householder"
    owes = person(name, period)
    in_head_family = person.benunit("benunit_contains_household_head", period)
    entered = rows_entered(person, name, period)
    if not entered.all() and not switched_off(person, name, period):
        worked_out = liable_in_own_right(person, period) & ~in_head_family
        owes = where(entered, owes, worked_out)
    couple = person("is_claimant_or_partner", period)
    return owes | (couple & ~in_head_family & person.benunit.any(owes & couple))


def commercial_rent_payers(person, period, *, housing_benefit):
    """The payers whom the rent rules leave out, apart from close relatives
    and people whose agreement isn't commercial. Housing Benefit also counts
    someone responsible for the head's child (HB reg 9(1)(d))."""
    payer = (
        rent_payers(person, period)
        & commercial_agreement(person, period)
        & ~close_relative_of_householder(person, period)
    )
    if housing_benefit:
        payer = payer & ~householder_is_childs_parent(person, period)
        excluded = person("housing_benefit_regulation_9_exclusion", period)
        couple = person("is_claimant_or_partner", period)
        payer = payer & ~excluded & ~(couple & person.benunit.any(couple & excluded))
    return payer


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
    # IS reg 3(4) depends on separate liability, even if neither agreement
    # qualifies for the commercial exclusion under reg 3(2A).
    liable = rent_payers(person, period) if payers_household else payer
    if not (liable | head_only | sharers_only).any():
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
    landlord = head_unit | liable
    for applies, excluded in (
        (head_family, sharers_only | (receives & lodgers)),
        (pays & ~head_family & ~sharer, landlord),
        (sharer & ~pays, head_only),
        (sharer & pays, landlord | head_only),
    ):
        if applies.any() and excluded.any():
            blocked = where(applies, blocks(excluded), blocked)
    if payers_household:
        # On other terms the head still counts, but separate payers do not.
        separate = benunit.any(couple & liable) & ~head_family & ~pays
        if separate.any():
            excluded = liable | (benunit.project(sharer) & head_only)
            blocked = where(separate, blocks(excluded), blocked)
    return blocked


def rent_rules_apply(benunit, period):
    """Whether there is a premium for the rent rules to allow: its rates have
    started and no reform switches it off."""
    return period.start.year >= FIRST_PREMIUM_RATE_YEAR and not switched_off(
        benunit, "severe_disability_premium", period
    )


def premium_after_rent_rules(
    benunit, period, parameters, payer, *, payers_household, baseline=None
):
    """The schedule baseline, plus the premium that only the rent rules allow.

    Leaving people out can only lift the bar, so the result is never less than
    the schedule baseline, including one supplied as an input. The rates start in
    2015-16, so in an earlier year only a supplied premium can count. A reform
    that switches the shared premium off leaves nothing to add.
    """
    if baseline is None:
        baseline = benunit("severe_disability_premium", period)
    if not rent_rules_apply(benunit, period):
        return baseline

    def blocks(excluded):
        return severe_disability_non_dependant(
            benunit, period, parameters, excluded=excluded
        )

    lifted = blocks(payer & False) & ~blocked_after_rent_rules(
        benunit, period, blocks, payer, payers_household=payers_household
    )
    before_test = benunit("severe_disability_premium_before_non_dependant_test", period)
    return where(lifted, max_(baseline, before_test), baseline)
