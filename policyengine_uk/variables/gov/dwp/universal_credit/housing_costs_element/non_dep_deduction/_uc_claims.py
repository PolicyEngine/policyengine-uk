"""Which Universal Credit claims can count a person in a shared home, and
sums over the people each claim counts."""

from policyengine_uk.model_api import *
from policyengine_uk.variables.household.consumption.rent._site_payment import (
    liable_for_rent_or_site,
    owes_site_payment,
)
from policyengine_uk.variables.household.income._householder_rent import (
    owner_lodges_with_householder,
    uc_disallowed_householder_rent,
)


def claim_home(benunit, period):
    """Use the claimant's home even if a child is temporarily away (para 11)."""
    household = benunit.simulation.populations["household"]
    member_home = household.members_entity_id
    claimant = benunit.members("is_uc_assessed_claimant", period)
    # With no claimant, or claimants in two homes, use household order.
    candidates = claimant | ~benunit.project(benunit.any(claimant))
    home = np.full(benunit.count, household.count, dtype=int)
    np.minimum.at(home, benunit.members_entity_id[candidates], member_home[candidates])
    return home


def in_claim_home(benunit, variable, period):
    """A household variable's value in the home each family claims for."""
    home = claim_home(benunit, period)
    household = benunit.simulation.populations["household"]
    # A family without members has no home. Its place in this array is unused.
    return household(variable, period)[np.minimum(home, household.count - 1)]


def tenant_by_share(benunit, period):
    """Families outside the head's that are tenants by a supplied share alone.

    A positive share is part of the same bill, as in uc_eligible_rent, even if
    nobody in the family is named on the tenancy. The tenancy lasts through a
    rent-free period, when the family owes nothing. Only a rented home has one,
    and a member's stay in another home doesn't affect it.
    """
    person = benunit.members
    rent_free = in_claim_home(benunit, "is_renting", period) & (
        in_claim_home(benunit, "rent", period) <= 0
    )
    return (
        ~benunit.any(person("is_liable_for_household_rent", period))
        & ~benunit("benunit_contains_household_head", period)
        & (benunit("share_of_household_rent", period) > 0)
        & (benunit("benunit_is_rent_liable", period) | rent_free)
    )


def housing_claims(benunit, period):
    """Which families can claim for the common tenancy, which pay the
    householder, which can claim only for a separate bill, and which are
    tenants of the home whether or not they claim."""
    person = benunit.members
    head_family = benunit("benunit_contains_household_head", period)
    listed = person("is_uc_assessed_claimant", period) | person(
        "is_child_or_qualifying_young_person_for_universal_credit", period
    )
    named = liable_for_rent_or_site(person, period)
    liable = benunit.any(listed & named) | tenant_by_share(benunit, period)
    claims = (
        benunit("uc_householder_rent_is_allowed", period)
        & benunit("is_uc_eligible", period)
        & benunit("claims_universal_credit", period)
        & benunit("would_claim_uc_housing_costs_element", period)
        & ~benunit("in_specified_or_temporary_accommodation", period)
    )
    # Para 11. When a family spans two homes, use the same home for
    # tenure as for the claim. Otherwise keep the family's own tenure.
    home = claim_home(benunit, period)
    household = benunit.simulation.populations["household"]
    split = benunit.any(household.members_entity_id != benunit.project(home))
    renting = where(
        split,
        in_claim_home(benunit, "is_renting", period),
        benunit("benunit_is_renting", period),
    )
    # Para 1(1)-(2). An owner is no renter, so cannot count a non-dependant,
    # unless they owe a qualifying payment for the site or mooring: that is a
    # rent payment too (Sch 1 para 2(c)-(d)). One who lodges with the
    # householder counts nobody (owner_lodges_with_householder).
    pays_for_site = owes_site_payment(benunit, period) & ~owner_lodges_with_householder(
        benunit, period
    )
    direct = liable & claims & (renting | pays_for_site)
    # Sch 2 para 5. A barred payment creates no lodging liability under
    # Sch 4 para 9(2)(e). The external tenancy still counts. The household
    # head's own family owes the householder nothing.
    lodging = ~head_family & benunit.any(
        listed
        & person("pays_rent_to_householder", period)
        & ~uc_disallowed_householder_rent(person, period)
    )
    # Sch 2 para 1 and Sch 4 para 1(2). A family is a renter only if its
    # claimants, or the children they are responsible for, owe the bill.
    owes = lodging | (benunit("uc_eligible_rent", period) > 0)
    separate = claims & ~direct & ~head_family & owes
    return direct, lodging, separate, liable


def household_units(benunit, period):
    """Group units stably by home. Each person gets their home's start and size."""
    home = claim_home(benunit, period)
    size = np.bincount(home)
    order = np.argsort(home, kind="stable")
    member_home = benunit.project(home)
    return order, (size.cumsum() - size)[member_home], size[member_home]


def claim_target(benunit, period):
    """Map each position to a benefit unit index, or -1 for no claim."""
    claim = benunit.members("uc_non_dependant_claim", period)
    order, start, size = household_units(benunit, period)
    valid = (claim > 0) & (claim <= size)
    target = np.full_like(claim, -1)
    target[valid] = order[start[valid] + claim[valid] - 1]
    return target


def child_responsibility(person, period):
    """Pair each group of children with the adults responsible for them."""
    claimant = person("is_uc_assessed_claimant", period)
    # Regs 4–5. A dependent young parent follows the adult responsible
    # for them. A young claimant or a parent heading their own unit can
    # still be responsible for a child.
    young = person("is_child_or_qualifying_young_person_for_universal_credit", period)
    parent = person("is_parent", period) & (
        ~young | claimant | ~person.benunit.any(claimant)
    )
    # Regs 4 and 4A(1)(c). A child's own relationship to the claimant
    # takes precedence over another adult's parent flag.
    head = person("is_resolved_household_head", period)
    relationship = person("householder_relationship", period)
    types = relationship.possible_values
    own = person("is_placed_for_adoption", period) | (
        (relationship == types.PARENT) & person.benunit.any(claimant & head)
    )
    # Reg 2. A close relative includes a son, daughter or stepchild, and the
    # other member of a relative's couple. So neither the householder nor their
    # partner is the parent of a child who is not a close relative.
    unrelated = relationship == types.NOT_CLOSE_RELATIVE
    householder = head | (claimant & person.benunit.any(claimant & head))
    for children, parents in (
        (~own & ~unrelated, parent),
        (~own & unrelated, parent & ~householder),
    ):
        other_parent = person.benunit.any(parents) & ~person.benunit.any(
            parents & claimant
        )
        yield children, where(other_parent, parents, claimant)
    yield own, claimant


def young_adult_exclusion_share(benunit, period, parameters):
    """Share of the year for which paras 4A to 4C gave a single claimant aged
    18 to 21 no housing costs element."""
    flagged = benunit("uc_young_adult_housing_costs_excluded", period)
    if not flagged.any():
        return np.zeros(benunit.count)
    person = benunit.members
    claimant = person("is_uc_single_or_joint_claimant", period)
    age = person("age", period)
    # Another adult's child in the family is not the claimant's.
    young = person(
        "is_child_or_qualifying_young_person_for_universal_credit", period
    ) & ~person("is_uc_claimant", period)
    responsible = np.zeros(benunit.count, dtype=bool)
    for children, adults in child_responsibility(person, period):
        responsible |= benunit.any(children & young) & benunit.any(adults & claimant)
    affected = (
        flagged
        & (benunit.sum(claimant) == 1)
        & benunit.any(claimant & (age >= 18) & (age < 22))
        & ~responsible
    )
    p = parameters(period).gov.dwp.universal_credit.elements.housing
    country = benunit.household("country", period)
    share = where(
        country == country.possible_values.NORTHERN_IRELAND,
        p.young_adult_exclusion.northern_ireland,
        p.young_adult_exclusion.great_britain,
    )
    return affected * share


def counts_in_own_family(benunit, period):
    """Whether each person counts in their own family's size criteria.

    A family that claims Universal Credit and is liable for the home's rent, or
    owes its own, counts only the people its claim counts, even if its rent is
    barred or it opts out of the housing element. The household head's family is
    liable by default, even in a home it owns. Other families keep all their
    members in their indicative size criteria.
    """
    person = benunit.members
    claiming_renter = (
        (
            benunit.any(
                person("is_liable_for_household_rent", period)
                | liable_for_rent_or_site(person, period)
            )
            | benunit("benunit_is_rent_liable", period)
            | tenant_by_share(benunit, period)
        )
        & benunit("claims_universal_credit", period)
        & benunit("is_uc_eligible", period)
    )
    target = claim_target(benunit, period)
    # Para 9(1)(b). The renter's own child needs no claim position. A child
    # for whom only another adult is responsible is not the renter's, even if
    # no claim counts the child (para 9(2)(g)).
    claimant = person("is_uc_assessed_claimant", period)
    own_child = ~person.benunit.any(claimant)
    for children, responsible in child_responsibility(person, period):
        own_child = own_child | (children & person.benunit.any(responsible & claimant))
    own_child &= person(
        "is_child_or_qualifying_young_person_for_universal_credit", period
    )
    return (
        ~benunit.project(claiming_renter)
        | (target == benunit.members_entity_id)
        | ((target < 0) & own_child)
    )


def sum_by_claim(benunit, period, values, local=None):
    """Sum values over the people each family's claim counts. With ``local``,
    also add those of the family's own members who count there (see
    counts_in_own_family)."""
    target = claim_target(benunit, period)
    assigned = target >= 0
    own = 0
    if local is not None:
        own = benunit.sum(values * (local & counts_in_own_family(benunit, period)))
        assigned &= target != benunit.members_entity_id
    return own + np.bincount(
        target[assigned], values[assigned], minlength=benunit.count
    )
