"""Which of the people in a student's home are the student's parents.

Nobody enters who is whose child, so the ages and families have to show it. Two
rules of student finance in England read the answer: the at-home rate
(Education (Student Support) Regulations 2011 reg 90(1)(a)) and the parents'
income (Sch 4 para 3(2)(a)).

A parent is taken to be at least 15 years older than the student. In a separate
family a parent is taken to be at most 50 years older, so that grandparents in
the home don't hide the parents.
"""

import numpy as np

from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_by

YOUNGEST_PARENT = 15
OLDEST_PARENT = 50
# A grown member of the parents' family who isn't flagged as a parent is taken for
# a brother or sister up to this many years older than the student. From here on
# it is likelier the student's parent, with the grandparents.
OLDEST_SIBLING = 20


def _adults_and_others(person, period, claimant):
    """Each family's youngest claimant or partner, and the eldest other member who
    may be the student's parent instead, by age. A likely brother or sister counts
    as five years younger, so that one limit of 15 years serves for all. Where the
    roles are entered, no age can cast doubt on them."""
    age = person("age", period)
    family = person.benunit
    eldest = family.max(np.where(claimant, age, 0))
    if is_supplied_input(person, "is_claimant_or_partner", period, claimant):
        return eldest, np.zeros_like(eldest)
    youngest = family.min(np.where(claimant, age, np.inf))
    # One flagged parent beside an adult at least 16 years younger can be a
    # parent and a grown child, not a couple.
    flagged = person("is_parent", period)
    mixed = family.any(claimant & flagged) & family.any(claimant & ~flagged)
    unclear = mixed & (eldest - youngest >= 16)
    grown_child = ~flagged & (eldest - age >= YOUNGEST_PARENT)
    doubt = age - grown_child * (OLDEST_SIBLING - YOUNGEST_PARENT)
    return np.where(unclear, 0, youngest), family.max(np.where(claimant, 0, doubt))


def _parent_age(eldest, youngest):
    # Two adults less than 15 years apart are a couple, so the younger may be a
    # step-parent of any age.
    return np.where(eldest - youngest < YOUNGEST_PARENT, eldest, youngest)


def has_unmarried_partner(person, period, independent_age):
    """Whether a person under 25 lives in a couple that is entered as not married.

    By law only a student of 25 or over has a partner without marriage or civil
    partnership (Sch 4 para 1(1)(i)). Without an entry every couple is married.
    """
    family = person.benunit
    return (
        person("is_claimant_or_partner", period)
        & family("is_couple", period)
        & ~family("is_married", period)
        & (person("age", period) < independent_age)
    )


def is_child_in_own_family(person, period, independent_age):
    """Whether the person is listed in the family of their own parents."""
    age = person("age", period)
    family = person.benunit
    claimant = person("is_claimant_or_partner", period)
    child = ~claimant & family.any(claimant)
    if is_supplied_input(person, "is_claimant_or_partner", period, claimant):
        return child
    youngest, other = _adults_and_others(person, period, claimant)
    eldest = family.max(np.where(claimant, age, 0))
    parent = _parent_age(eldest, youngest)
    child &= (parent >= age + YOUNGEST_PARENT) & (other < age + YOUNGEST_PARENT)
    # Two adults entered as not married, the elder at least 15 years older, are a
    # lone parent and a grown child, whom is_claimant_or_partner reads as a couple.
    child |= (
        has_unmarried_partner(person, period, independent_age)
        & ~person("is_parent", period)
        & (eldest >= age + YOUNGEST_PARENT)
    )
    return child | is_parent_in_grandparents_family(person, period)


def is_parent_in_grandparents_family(person, period):
    """Whether the person has a child in the family of the child's grandparents.

    ``is_claimant_or_partner`` takes the only flagged parent for the partner of
    an older adult, so ages decide unless the roles are entered.
    """
    age = person("age", period)
    family = person.benunit
    claimant = person("is_claimant_or_partner", period)
    is_parent = person("is_parent", period)
    has_child = is_parent & (family.min(age) <= age - YOUNGEST_PARENT)
    if is_supplied_input(person, "is_claimant_or_partner", period, claimant):
        return has_child & ~claimant & family.any(claimant)
    rank = person.get_rank(family, -age)
    eldest = family.max(np.where(rank == 0, age, 0))
    second = family.max(np.where(rank == 1, age, 0))
    # A couple with a child are both flagged, so an adult who isn't is no partner.
    lone = ~family.any((rank == 0) & is_parent)
    return has_child & (
        (second >= age + YOUNGEST_PARENT) | (lone & (eldest >= age + YOUNGEST_PARENT))
    )


class ParentsInAnotherFamily:
    """The one other family in the home that can be a person's parents.

    ``found`` is true where exactly one other family has a member old enough to
    be a parent, and its ages show who the parents are.
    """

    def __init__(self, person, period):
        self.household = person.household
        age = person("age", period)
        claimant = person("is_claimant_or_partner", period)
        youngest, other = _adults_and_others(person, period, claimant)
        parent = _parent_age(person.benunit.max(np.where(claimant, age, 0)), youngest)
        eldest = person.get_rank(person.benunit, -age) == 0
        rank = person.get_rank(person.household, -age, condition=eldest)
        old_enough = age + YOUNGEST_PARENT
        self.families, number, clear = [], 0, False
        # One pass for each family of the largest home. Its eldest stands for it.
        for place in range(int(rank.max()) + 1):
            stands = rank == place
            parent_age = self._from(stands, youngest)
            can_be = (
                (self._from(stands, age) >= old_enough)
                & (parent_age <= age + OLDEST_PARENT)
                & ~person.benunit.any(stands)
            )
            clear |= (
                can_be
                & (self._from(stands, parent) >= old_enough)
                & (self._from(stands, other) < old_enough)
            )
            number = number + can_be
            self.families.append((stands, can_be))
        self.found = clear & (number == 1)

    def _from(self, stands, amount):
        return self.household.sum(np.where(stands, amount, 0))

    def amount(self, benunit_amount):
        """The parents' family's amount, and nothing where none was found."""
        total = sum(
            np.where(can_be, self._from(stands, benunit_amount), 0)
            for stands, can_be in self.families
        )
        return np.where(self.found, total, 0)


def parents_home_is_likely(person, period, parents, independent_age):
    """Whether a person whose parents may be another family in the home can be
    taken to live with them when nobody has entered where they live."""
    claimant = person("is_claimant_or_partner", period)
    couple = claimant & person.benunit("is_couple", period)
    # An older student with a partner or a child may have a parent living with
    # them, in the student's own home.
    young_or_alone = (person("age", period) < independent_age) | ~(
        couple | person("is_parent", period)
    )
    # One older adult in a private let can be a flatmate. Only a supplied tenure
    # shows a let: the default tenure is not evidence.
    may_share = np.zeros_like(claimant, dtype=bool)
    if supplied_by(person.household, "tenure_type", period):
        tenure = person.benunit("benunit_tenure_type", period)
        adults = person.benunit.sum(claimant)
        may_share = (tenure == tenure.possible_values.RENT_PRIVATELY) & (
            parents.amount(adults) == 1
        )
    lodger = person.benunit.any(person("pays_rent_to_householder", period))
    return (
        parents.found
        & young_or_alone
        & ~may_share
        & ~lodger
        & ~person("is_resolved_household_head", period)
    )
