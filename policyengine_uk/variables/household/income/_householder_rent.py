from policyengine_uk.model_api import *
from policyengine_uk.variables.household.income.pays_rent_to_householder import (
    householder_rent_amounts,
    personal_rent_amounts,
)


def householder_rent_facts_known(person, period):
    """A supplied fact for the person or their claimant partner."""
    relationship = person("householder_relationship", period)
    agreement = person("householder_rent_agreement_type", period)
    known = (relationship != relationship.possible_values.UNKNOWN) | (
        agreement != agreement.possible_values.UNKNOWN
    )
    claimant = person("is_claimant_or_partner", period)
    return known | (claimant & person.benunit.any(known & claimant))


def _is_close_relative(relationship):
    types = relationship.possible_values
    return (relationship == types.CLOSE_RELATIVE) | (relationship == types.PARENT)


def close_relative_of_householder(person, period):
    close = _is_close_relative(person("householder_relationship", period))
    claimant = person("is_claimant_or_partner", period)
    return close | (claimant & person.benunit.any(close & claimant))


def householder_is_childs_parent(person, period):
    """HB reg 9(1)(d) covers the claimant or partner responsible for a child
    of the landlord. Reg 20 follows normal residence. A child is under 16
    (SSCBA 1992 s.137), distinct from a qualifying young person.
    """
    relationship = person("householder_relationship", period)
    parent = relationship == relationship.possible_values.PARENT
    if not parent.any():
        return parent
    child = person("is_child_for_child_benefit", period) & person(
        "is_child_or_young_person_for_legacy_benefits", period
    )
    return person("is_claimant_or_partner", period) & person.benunit.any(parent & child)


def commercial_agreement(person, period):
    """Commercial terms, retaining the existing assumption for unknowns."""
    agreement = person("householder_rent_agreement_type", period)
    types = agreement.possible_values
    noncommercial = agreement == types.NON_COMMERCIAL
    paid = add(person, period, ["rent_paid_as_boarder", "rent_paid_as_lodger"])
    claimant = person("is_claimant_or_partner", period)
    # An inferred partner shares the payer's agreement. A separately supplied
    # agreement takes precedence over this existing couple-room convention.
    inherited = (
        (agreement == types.UNKNOWN)
        & (paid <= 0)
        & claimant
        & person.benunit.any(noncommercial & claimant)
    )
    return ~noncommercial & ~inherited


def commercial_payer_to_householder(person, period):
    return person("pays_rent_to_householder", period) & commercial_agreement(
        person, period
    )


def uc_commercial_payer(person, period):
    """UC Sch 4 para 9(2)(d) covers both tenants and commercial lodgers."""
    return person(
        "is_liable_for_household_rent", period
    ) | commercial_payer_to_householder(person, period)


def ctr_commercial_payer(person, period):
    # CTR reg 9(3)(a) and HB regs 3(3) and 9(1)(a)-(b).
    return commercial_payer_to_householder(
        person, period
    ) & ~close_relative_of_householder(person, period)


def disallowed_householder_rent(person, period):
    # The common exclusions under UC reg 25 and Sch 2 para 5, and HB reg 9(1)(a)-(b).
    return person("pays_rent_to_householder", period) & ~ctr_commercial_payer(
        person, period
    )


def hb_commercial_payer(person, period):
    # HB reg 3(3) also restores a payer caught by reg 9(1)(d).
    return ctr_commercial_payer(person, period) & ~householder_is_childs_parent(
        person, period
    )


def joint_tenant_outside_hb_family(person, period):
    """HB reg 13D(12) leaves out a joint tenant only if they are "not a member
    of the claimant's household". The claimant's child or young person is a
    member, even with their name on the tenancy.
    """
    return (
        person("is_liable_for_household_rent", period)
        & ~person("is_claimant_or_partner", period)
        & ~person("is_child_or_young_person_for_legacy_benefits", period)
    )


def hb_tenant_other_than_householder(person, period):
    """The tenant on an HB claim that does not include the person paid."""
    claimant = person("is_claimant_or_partner", period)
    head = person("is_resolved_household_head", period)
    return (
        claimant
        & person("is_liable_for_household_rent", period)
        & ~person.benunit.any(head & claimant)
    )


def commercial_payer_to_head_only(person, period, *, housing_benefit=False):
    """HB reg 3(2)(e)(i), SSI 2012/319 reg 3(2)(e) and SI 2012/2885
    reg 9(2)(e) exclude a commercial payer only for the person they pay.
    A joint tenant personally liable for rent stays excluded under (d).
    """
    known = householder_rent_facts_known(person, period)
    if not known.any():
        return known
    commercial = hb_commercial_payer if housing_benefit else ctr_commercial_payer
    residence = person.benunit("non_dependant_normally_resides_with", period)
    liable = person("is_liable_for_household_rent", period)
    if housing_benefit:
        sharer = hb_tenant_other_than_householder(person, period)
        # HB reg 3(2)(a). A tenant's own partner belongs to their claim.
        claimant = person("is_claimant_or_partner", period)
        liable = liable | (claimant & person.benunit.any(claimant & liable))
    else:
        sharer = person.benunit(
            "liable_for_share_of_household_rent", period
        ) & ~person.benunit("benunit_contains_household_head", period)
    return (
        commercial(person, period)
        & known
        & ~liable
        & person.household.any(sharer)
        & (residence != residence.possible_values.HOUSEHOLD_HEAD_FAMILY)
    )


def commercial_payer_excluded_by_uc(person, period):
    """The commercial payers HB counts as non-dependants but UC excludes."""
    return commercial_payer_to_householder(person, period) & (
        close_relative_of_householder(person, period)
        | householder_is_childs_parent(person, period)
    )


def separate_lodger_liability(person, period):
    """A joint tenant does not owe another adult's separate bill to the head."""
    return (
        is_joint_tenant(person.benunit, period)
        & ~person("is_claimant_or_partner", period)
        & ~person("is_liable_for_household_rent", period)
        & householder_rent_facts_known(person, period)
        & person("pays_rent_to_householder", period)
    )


def hb_excluded_householder_rent(person, period):
    # HB regs 8 and 12B(4). Residence affects non-dependant deductions
    # under reg 3(4), but cannot transfer a separate bill to a joint tenant.
    barred = person("pays_rent_to_householder", period) & ~hb_commercial_payer(
        person, period
    )
    return barred | separate_lodger_liability(person, period)


def uc_disallowed_householder_rent(person, period):
    """UC also bars rent owed to a responsible child's close relative."""
    relationship = person("householder_relationship", period)
    claimant = person("is_uc_assessed_claimant", period)
    responsible_child = (
        person("is_child_or_qualifying_young_person_for_universal_credit", period)
        & ~claimant
    )
    child_relative = person.benunit.any(
        responsible_child & _is_close_relative(relationship)
    )
    # GB and NI UC Schedule 2 paragraph 5(1)(c)(iii).
    return (
        disallowed_householder_rent(person, period)
        | (~claimant & separate_lodger_liability(person, period))
        | (person("pays_rent_to_householder", period) & claimant & child_relative)
    )


def is_joint_tenant(benunit, period):
    """A family sharing the landlord's rent with the household head."""
    sharer = benunit("liable_for_share_of_household_rent", period) | (
        benunit("share_of_household_rent", period) > 0
    )
    return sharer & ~benunit("benunit_contains_household_head", period)


def only_landlord_rent_remains(benunit, period, barred):
    """A joint tenant whose householder liabilities are all excluded."""
    payer = benunit.members("pays_rent_to_householder", period)
    return (
        is_joint_tenant(benunit, period)
        & benunit.any(barred)
        & benunit.all(~payer | barred)
    )


def claim_share_of_direct_rent(benunit, period, *, uc_listed=None):
    """Fraction of the family’s direct rent owed by the claim.

    UC Sch 4 paras 2, 24 and 35 count listed tenants. HB reg 12B(4)
    follows personal rent proportions where at least two are recorded.
    A single amount is also how personal_rent records an unsplit bill.
    """
    person = benunit.members
    liable = person("is_liable_for_household_rent", period)
    if uc_listed is not None:
        claimant = person("is_uc_assessed_claimant", period)
        listed = uc_listed
        weights = liable
    else:
        listed = claimant = person("is_claimant_or_partner", period)
        net, _ = personal_rent_amounts(person, period)
        amounts = net * liable
        split = benunit.sum(amounts > 0) >= 2
        weights = where(benunit.project(split), amounts, liable)
    # Another family can have its own bill without sharing the head's
    # tenancy. Its claimant and partner owe that bill in full.
    payer = person("pays_rent_to_householder", period)
    own_bill = (
        ~benunit("benunit_contains_household_head", period)
        & benunit("benunit_is_rent_liable", period)
        & benunit.any(claimant)
        & (
            ~benunit.any(payer)
            | (
                benunit("benunit_rent", period)
                > benunit.sum(payer * person("personal_rent", period))
            )
            | (benunit("share_of_household_rent", period) > 0)
        )
    )
    total = benunit.sum(weights)
    return np.divide(
        benunit.sum(weights * listed),
        total,
        out=own_bill.astype(float),
        where=total > 0,
    )


def _lodging_rent(benunit, period, gross, uc_listed):
    """Return the family's lodging bill and the amount covered by this claim."""
    person = benunit.members
    payer = person("pays_rent_to_householder", period)
    if not payer.any():
        return 0, 0
    landlord_rent, personal = householder_rent_amounts(benunit, period)
    total = benunit.sum(personal * payer)
    # Only infer arrears from the family total when there is no personal
    # breakdown. A known payment belongs to its payer.
    unallocated = max_(0, gross - landlord_rent) * benunit.any(payer)
    lodging = where(total > 0, min_(gross, total), unallocated)
    if uc_listed is not None:
        allowed = uc_listed & ~uc_disallowed_householder_rent(person, period)
    else:
        allowed = person(
            "is_claimant_or_partner", period
        ) & ~hb_excluded_householder_rent(person, period)
    allowed = payer & allowed
    covered = np.divide(
        benunit.sum(personal * allowed),
        total,
        out=benunit.any(allowed).astype(float),
        where=total > 0,
    )
    return lodging, lodging * covered


def rent_after_householder_liability_test(benunit, period, *, uc_listed=None):
    """Apply the claim's share to direct rent and add its eligible lodging."""
    gross = benunit("benunit_rent", period)
    lodging, covered = _lodging_rent(benunit, period, gross, uc_listed)
    direct = gross - lodging
    if uc_listed is not None:
        # UC Sch 4 paras 24(4) and 35(4) divide one bill by everyone
        # liable, even if tenants in different families pay unequal amounts.
        person = benunit.members
        liable = person("is_liable_for_household_rent", period)
        tenants = benunit.sum(liable)
        all_tenants = benunit.max(person.household.sum(liable))
        bill = benunit.household("rent", period)
        direct = where(
            (tenants > 0) & (all_tenants > tenants) & (bill > 0),
            bill * tenants / max_(1, all_tenants),
            direct,
        )
    share = claim_share_of_direct_rent(benunit, period, uc_listed=uc_listed)
    return direct * share + covered


def householder_housing_claim_allowed(benunit, period, rent_variable, barred=None):
    if barred is None:
        barred = hb_excluded_householder_rent(benunit.members, period)
    return ~(benunit.any(barred) & (benunit(rent_variable, period) <= 0))
