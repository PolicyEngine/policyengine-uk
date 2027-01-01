"""Attribute current awards once across a home with a stopped carer award."""

import numpy as np


def resident_carers(person, period, element_counts=True):
    """Partners caring for the same person have one relevant entitlement
    between them (SSCBA 1992 s.70(7ZA) and (7A))."""
    receives = person("receives_carer_benefit", period)
    partner_receives = person.benunit.any(
        person("is_claimant_or_partner", period) & receives
    )
    same_person = person.benunit(
        "partners_care_for_same_severely_disabled_person", period
    )
    element = person("has_uc_award_with_carer_element", period)
    return receives | (element & element_counts & ~(same_person & partner_receives))


def match_hospital_carers(
    person, period, stopped, carer, original, *, element_counts=True
):
    """Return the people cared for by residents after hospital deeming.

    Only a couple triggers rematching, but no stopped award identifies a
    current recipient. Where UC carers are excluded from the pool, exclude
    their stated recipients too. Everybody with a stated carer keeps one; Council
    Tax Reduction still leaves out a carer from outside the home. For the
    remaining places keep the ordinary preference for care within a family,
    then take claimants and partners in order of their family's eldest member.
    Stated claimants and partners come before stated children, in any order
    of entry.
    These are attribution assumptions, not statutory priorities.
    """
    adult = person("is_claimant_or_partner", period)
    couple_stopped = stopped & adult & person.benunit("is_couple", period)
    eligible = person("is_severely_disabled_for_carers_allowance", period) & ~stopped
    kind = person("carer_benefit_for_caring_for_this_person", period)
    eligible &= element_counts | (
        kind != kind.possible_values.UNIVERSAL_CREDIT_CARER_ELEMENT
    )
    stated = kind != kind.possible_values.NOT_STATED
    total = person.household.sum(carer)
    # A stated carer whom no award here can be lives elsewhere: that person
    # keeps them, and takes no award in the home. This asks for a carer at home,
    # also one whose carer element isn't counted yet.
    at_home = person.household.any(resident_carers(person, period))
    outside = eligible & stated & at_home & (total <= carer)
    # A sole carer cannot care for themselves. With two or more awards distinct
    # recipients can be paired without any self-care, unless a stated benefit
    # takes every award but the carer's own.
    eligible &= total > carer

    age = person("age", period)
    eldest = person.get_rank(person.benunit, -age) == 0
    by_age = person.get_rank(person.household, -age, condition=eldest)
    unit_order = person.benunit.max(by_age)

    # Reserve the usual within-family places, allowing a stated child to
    # displace a claimant. Rank all targets together so a stated person in
    # another family can also take priority over an inferred match.
    local = person.benunit.sum(carer)
    within = eligible & (local > carer)
    priority = 4 * ~stated + 2 * ~adult + carer
    within &= person.get_rank(person.benunit, priority, condition=within) < local
    # An adult without a carer in the family takes one only if another family
    # has an award that is not used within it.
    spare = local - person.benunit.sum(within)
    free = total - person.household.sum(within)
    target = eligible & (stated | within | (adult & (free > spare)))
    # Use ranks as separate keys. No shift in age can reverse a close pair.
    tier = np.where(stated, 1 - adult, np.where(within, 2, 3))
    width = len(age) + 1
    order = tier * width + unit_order
    # A stated carer is kept also where more people are stated than awards are
    # counted, as where one of the carers lives elsewhere.
    matched = outside | (
        target
        & (
            stated
            | (person.get_rank(person.household, order, condition=target) < total)
        )
    )
    return np.where(person.household.any(couple_stopped), matched, original)
