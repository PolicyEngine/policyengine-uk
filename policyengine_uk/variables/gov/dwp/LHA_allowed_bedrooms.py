from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction.uc_non_dependant_claim import (
    assigned_from_renter_family,
    sum_by_uc_non_dependant_claim,
    uc_non_dependant_child_claim,
    uc_other_family_non_dependants,
)


def child_bedrooms(boys_under_10, boys_10_to_15, girls_under_10, girls_10_to_15):
    """The fewest bedrooms that hold children two to a room, where two
    children may share if they are of the same sex or both under 10.

    The arguments count children under 16: boys and girls under 10, and boys
    and girls aged 10 to 15.
    """
    # First, have over-10s share where possible
    over_10_rooms = (boys_10_to_15 + 1) // 2 + (girls_10_to_15 + 1) // 2
    # There may children over 10 still not sharing
    space_for_boy_under_10 = boys_10_to_15 % 2
    space_for_girl_under_10 = girls_10_to_15 % 2
    # Have those spaces filled where possible by children under 10
    left_over_boys_under_10 = max_(boys_under_10 - space_for_boy_under_10, 0)
    left_over_girls_under_10 = max_(girls_under_10 - space_for_girl_under_10, 0)
    # The remaining children must share in pairs
    under_10_rooms = (left_over_boys_under_10 + left_over_girls_under_10 + 1) // 2
    return over_10_rooms + under_10_rooms


def bedrooms_for_children(
    benunit,
    period,
    own_child=None,
    other_child=None,
    counts_other_children=None,
    dep_claim=None,
):
    """Bedrooms for the children under 16 in the family's size criteria.

    ``own_child`` marks the family's members counted as its children (by
    default, every member under 16). ``other_child`` marks people under 16 in
    other families of the household who count in this family's size
    criteria, such as a non-dependant's child; they share rooms with the
    family's own children. ``counts_other_children`` marks the families that
    count them (by default, every family). ``dep_claim`` gives each routed
    child their destination claim. Use child_bedrooms to find the fewest
    bedrooms across all three groups.
    """
    person = benunit.members
    age = person("age", period)
    male = person("is_male", period)
    under_16 = age < 16
    under_10 = age < 10
    if own_child is None:
        own_child = under_16
    own_child = own_child & under_16

    def count(group):
        own = benunit.sum(own_child & group)
        if dep_claim is not None:
            own += sum_by_uc_non_dependant_claim(benunit, dep_claim, under_16 & group)
        if other_child is None:
            return own
        others = benunit.max(person.household.sum(other_child & under_16 & group))
        if counts_other_children is None:
            return own + others
        return own + where(counts_other_children, others, 0)

    return child_bedrooms(
        count(under_10 & male),
        count(~under_10 & under_16 & male),
        count(under_10 & ~male),
        count(~under_10 & under_16 & ~male),
    )


def other_family_non_dependants(benunit, period, claim, dep_claim):
    """Non-dependants the default claim pools, including children.

    The per-person assignment handles ordinary adults and older foster
    children separately (Sch 4 para 9(2)(c) and (f)). It routes children and
    qualifying young people in separate non-renting families with a claimant
    or partner the model treats as responsible (para 9(2)(g)).
    """
    person = benunit.members
    other_family = uc_other_family_non_dependants(person, period)
    qualifying = person("is_qualifying_young_person_for_universal_credit", period)
    responsible = person(
        "is_child_or_qualifying_young_person_for_universal_credit", period
    )
    no_one_responsible = (
        person("is_child_for_universal_credit", period) | qualifying
    ) & ~responsible
    own_claim = (
        benunit("benunit_is_rent_liable", period)
        & benunit("is_uc_eligible", period)
        & benunit("claims_universal_credit", period)
    )
    counted = benunit("uc_non_dependants_counted", period)
    in_unit = person("is_benefit_unit_non_dependant_for_universal_credit", period)
    passed_on = in_unit & ~benunit.project(own_claim | counted)
    unassigned = (claim == 0) & (dep_claim == 0)
    return unassigned & where(other_family, ~no_one_responsible, passed_on)


class LHA_allowed_bedrooms(Variable):
    value_type = float
    entity = BenUnit
    label = "The number of bedrooms covered by LHA for the benefit unit"
    documentation = (
        "Universal Credit counts one room for the renter or couple, one for "
        "each qualifying young person the renter is responsible for, and one "
        "for each adult non-dependant in the renter's extended benefit unit. "
        "uc_non_dependant_claim assigns each adult non-dependant to one "
        "renter's claim. The size criteria also include children's shared "
        "rooms and rooms for overnight care and foster parents "
        "(see LHA_additional_bedrooms). "
        "The formula treats the household head as liable for the rent, so a "
        "head who does not claim is not a non-dependant (para 9(2)(d)); a "
        "head who is a qualifying young person the renter is responsible for "
        "keeps their bedroom. The children are the renter's own children and "
        "the children of the household's non-dependants, such as a grandchild "
        "whose parent lives with the renter. A child or qualifying young "
        "person in a separate non-renting survey family follows the "
        "assignment of the family's claimant or partner whom the model "
        "treats as responsible. Children under 16 "
        "share rooms under the same size criteria. A child or qualifying "
        "young person no one is responsible for, "
        "such as a foster child or another child looked after by a local "
        "authority, is not a non-dependant and has no bedroom, in this family "
        "or another; a child placed for adoption is the adopter's "
        "responsibility (reg 4A(1)(c)) and counts. A foster child aged 16 or "
        "17 who is not a qualifying young person is not a non-dependant of "
        "their foster parent (para 9(2)(c)), but another renter's claim can "
        "count them. Joint tenants and other sharers of the rent, boarders "
        "and lodgers do not count as non-dependants. A boarder's or lodger's "
        "child or qualifying young person adds none either: no one in the "
        "renter's extended benefit unit is responsible for them (see "
        "is_uc_non_dependant_of_household_head)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/10",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/12",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/4",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/4A",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/5",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        # A child is a person under 16 (WRA 2012 s.40).
        aged_16_or_over = person("age", period) >= 16
        family_member = aged_16_or_over & ~person("is_claimant_or_partner", period)
        # UC Regs 2013 reg 4: a person is responsible for a child or
        # qualifying young person who normally lives with them, but no one is
        # responsible for one looked after by a local authority (reg 4(6)(a)),
        # such as a foster child, unless reg 4A applies (for example (1)(c), a
        # child placed for adoption).
        responsible = person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        )
        # Para 10(1)(b) and (c) separate young people the renter is
        # responsible for from adult non-dependants.
        qualifying_young_person = family_member & responsible
        claim = person("uc_non_dependant_claim", period)
        dep_claim = uc_non_dependant_child_claim(person, period, claim)
        routed = assigned_from_renter_family(person, period, claim)
        family_non_dependant = (
            person("is_benefit_unit_non_dependant_for_universal_credit", period)
            & ~routed
        )
        family_rooms = benunit.sum(qualifying_young_person | family_non_dependant)
        assigned_rooms = sum_by_uc_non_dependant_claim(
            benunit, claim + dep_claim, aged_16_or_over
        )
        counted = benunit("uc_non_dependants_counted", period)
        non_dependant = other_family_non_dependants(benunit, period, claim, dep_claim)
        # Para 10(1)(c): a non-dependant from another family who is not a
        # child.
        non_dependants = counted * benunit.max(
            person.household.sum(non_dependant & aged_16_or_over)
        )
        # Para 10(1)(d)-(f): the children in the extended benefit unit, the
        # renter's own and their non-dependants', allotted to the fewest
        # bedrooms (para 10(2)). A foster child under 16 is in no one's
        # extended benefit unit (paras 9(1)(b), 9(2)(c) and (g); reg 4(6)(a)).
        children = bedrooms_for_children(
            benunit,
            period,
            own_child=responsible,
            other_child=non_dependant,
            counts_other_children=counted,
            dep_claim=dep_claim,
        )
        # Para 10(3)(b) and para 12: additional bedrooms.
        additional = benunit("LHA_additional_bedrooms", period)
        return (
            1 + family_rooms + assigned_rooms + non_dependants + children + additional
        )
