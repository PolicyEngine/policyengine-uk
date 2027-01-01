from policyengine_uk.model_api import *
from policyengine_uk.utils.entered_couples import (
    COUPLE_INPUTS,
    couple_entry,
    is_entered_as_couple,
)


class is_claimant_or_partner(Variable):
    documentation = """
    The single adult or couple a benefit unit is formed around.

    In benefit law this is the claimant and their partner, as opposed to the
    children and young persons they are responsible for (SSCBA 1992 s.137(1)
    "family"; WRA 2012 ss.39-40; SPCA 2002 s.17; TCA 2002 s.3). The same two
    people are the spouses or civil partners for income tax purposes when the
    benefit unit is a married couple. A benefit unit has one claimant, or a
    couple: never more than two.

    Datasets or users can supply this directly. Otherwise it is inferred from
    benefit-unit structure, which follows the Family Resources Survey: a single
    adult or a couple plus dependent children.

    - Only HBAI adults (`is_hbai_adult`) can be a claimant or partner.
    - The claimant is the benefit-unit head (the eldest adult head if more
      than one is given), or the eldest adult if the head is not an adult.
    - The partner is one other member: the eldest other member flagged as a
      parent (`is_parent`) if there is one, otherwise the eldest other adult
      who is not presumed to be the claimant's child. A member at least 16
      years younger than the claimant is presumed to be their child if they
      are under 20, and a member at least 20 years younger is presumed their
      child at any age (PolicyEngine presumptions for households entered
      without relationships).
    - Where the benefit unit is entered as a couple (`is_married`, `is_couple`
      or `relation_type`) and these rules find no partner, the eldest other
      adult is the partner, whatever the age gap. With no other adult, an
      entry of `is_couple` or `relation_type` makes the eldest other member of
      16 or over the partner. `is_married` doesn't: a married parent whose
      spouse lives elsewhere can have a child of 16 or 17.
    - An entry of `is_couple` or `relation_type` that says the family is not a
      couple doesn't undo a partner these rules find. Enter two adults who
      aren't a couple as two benefit units in one household.
    - The under-20 limit is lifted when the claimant is flagged as a parent
      and no member under 20 and at least 16 years younger is there to explain
      the flag. So a lone parent flagged `is_parent` who is the claimant and
      lives only with an unflagged son or daughter at least 16 years younger
      is single, and the son or daughter is neither claimant nor partner.
    - When a child under 20 does explain the flag, the limit stays. A flagged
      claimant with an unflagged adult 16 to 19 years younger and a younger
      child is read as a couple with that child, and a lone parent with both
      an adult child 16 to 19 years younger and a younger child is read the
      same way.
    - Without any parent flag, a member aged 20 or over is presumed a child
      only when at least 20 years younger. In the Family Resources Survey,
      co-resident adults 20 or more years apart are mostly in separate benefit
      units, while those 16 to 19 years apart are mostly couples. A couple 20
      or more years apart entered neither with roles nor as a couple, whose
      elder is the claimant
      (the head, or the eldest adult when no adult head is given), is
      therefore assessed as a single claimant unless the younger is flagged as
      a parent; supply `is_claimant_or_partner` for such a couple. Survey
      datasets can supply it from the survey's own benefit units.
    - Flags follow the Family Resources Survey convention: in a benefit unit
      with children, both members of the couple are flagged as parents. When
      relationships are known, supply this variable for everyone (true for
      the claimant and any partner, false for everyone else) rather than
      relying on the presumption.
    - If the claimant is not flagged as a parent but two or more other members
      are, the two eldest of those are the claimant and partner instead (for
      example parents living in a grandparent's benefit unit).
    - If the claimant is not flagged as a parent and exactly one other HBAI
      adult is, that adult is the partner whatever the age gap (for example an
      unflagged grandparent head with a flagged daughter is read as a couple).
      Supply this variable for such households.
    - Any further adults are neither claimant nor partner.
    - In an entry for several years, a member left out is still inferred: nobody
      entered as false is chosen, and the members entered as true take the two
      places first. In an entry for one year, a member left out counts as false.
    """

    value_type = bool
    entity = Person
    label = "Claimant or partner"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/137",
        "https://www.legislation.gov.uk/ukpga/2012/5/section/39",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/17",
        "https://www.legislation.gov.uk/ukpga/2002/21/section/3",
    )

    def formula(person, period, parameters):
        p = parameters(period).household.demographic.benefit_unit.presumed_child
        age = person("age", period)
        # Someone entered as neither takes no place. A role left out is inferred.
        supplied, roles = couple_entry(person, "is_claimant_or_partner", period)
        ruled_out = supplied & ~roles
        adult = person("is_hbai_adult", period) & ~ruled_out
        is_head = person("is_benunit_head", period)
        head_is_adult = person.benunit.any(is_head & adult)
        eldest_adult = adult & (
            person.get_rank(person.benunit, -age, condition=adult) == 0
        )
        # With more than one head (malformed input), the eldest adult head.
        adult_head = is_head & adult
        eldest_adult_head = adult_head & (
            person.get_rank(person.benunit, -age, condition=adult_head) == 0
        )
        claimant = where(head_is_adult, eldest_adult_head, eldest_adult)
        claimant_age = person.benunit.max(where(claimant, age, -np.inf))
        identified_parent = adult & person("is_parent", period)
        other_parent = identified_parent & ~claimant
        claimant_is_parent = person.benunit.any(claimant & identified_parent)
        # Two flagged parents other than a non-parent claimant are the couple.
        parents_are_couple = (person.benunit.sum(other_parent) >= 2) & ~(
            claimant_is_parent
        )
        parent_couple = other_parent & (
            person.get_rank(person.benunit, -age, condition=other_parent) < 2
        )
        gap = claimant_age - age
        large_gap = gap >= p.minimum_age_gap
        young_child = (age < p.age_limit) & large_gap
        # A flagged claimant with no young child to explain the flag is the
        # parent of a much younger member at any age. Without that, only the
        # larger any-age gap overrides the age limit.
        flag_unexplained = claimant_is_parent & ~person.benunit.any(young_child)
        presumed_child = (((age < p.age_limit) | flag_unexplained) & large_gap) | (
            gap >= p.minimum_age_gap_at_any_age
        )
        other_adult = adult & ~claimant & ~presumed_child
        pool = where(person.benunit.any(other_parent), other_parent, other_adult)
        # A couple entered as one has a partner, whatever the age gap.
        child_age = parameters(
            period
        ).household.demographic.hbai.dependent_child.age_limit
        entered = is_entered_as_couple(person.benunit, period)
        as_a_couple = is_entered_as_couple(person.benunit, period, COUPLE_INPUTS)
        for entry, candidate in (
            (entered, adult),
            (as_a_couple, (age >= child_age) & ~ruled_out),
        ):
            pool = where(
                person.benunit.project(entry) & ~person.benunit.any(pool),
                candidate & ~claimant,
                pool,
            )
        partner = pool & (person.get_rank(person.benunit, -age, condition=pool) == 0)
        inferred = where(parents_are_couple, parent_couple, claimant | partner)
        # The people named take the two places first, then the claimant, then
        # the partner.
        spare = inferred & ~roles
        order = person.get_rank(
            person.benunit, where(claimant, -np.inf, -age), condition=spare
        )
        return roles | (spare & (order < 2 - person.benunit.sum(roles)))
