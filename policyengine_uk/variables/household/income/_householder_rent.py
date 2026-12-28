from policyengine_uk.model_api import *
from policyengine_uk.utils.contributed_rent import (
    recorded_family_rent,
    recorded_personal_rent,
    rent_multiplier,
)
from policyengine_uk.utils.single_precision import exact_pence
from policyengine_uk.variables.household.consumption.rent._site_payment import (
    has_owner_site_payment,
    liable_for_rent_or_site,
    owes_site_payment,
    rent_liability,
)
from policyengine_uk.variables.household.consumption.rent.liable_for_share_of_household_rent import (
    shares_rent_with_head,
)
from policyengine_uk.variables.household.income.pays_rent_to_householder import (
    householder_rent_pence,
    household_total_over_families,
    personal_rent_amounts,
)


def site_payment_owed(benunit, period, direct):
    """In a home with a site or mooring payment, how much each family owes.

    ``direct`` is the amount each family reports beyond lodging. Return the
    families in such homes and their amounts. Amounts that fit within the
    household's rent are separate payments, or the part of one payment that
    each family bears. Each family keeps its own (UC Sch 4 paras 24(5) and
    35(5), HB reg 12B(4)). Amounts that add up to more than the rent report the
    same bill more than once, so they don't show who pays what. Divide the bill
    by the number of people liable, as UC Sch 4 paras 24(4) and 35(4) do. HB
    reg 12B(4) looks to that number too, and one division for both benefits
    can't pay a bill twice.
    """
    site = has_owner_site_payment(benunit, period)
    if not site.any():
        return site, direct
    person = benunit.members
    people = benunit.sum(liable_for_rent_or_site(person, period))
    # Nobody rents an owned home, so its families never share the rent as joint
    # tenants. Their own amounts decide, including amounts of zero.
    amounts = exact_pence(max_(0, direct))
    rent_liable, _ = rent_liability(benunit, period)
    owes = (amounts > 0) & rent_liable & (site | (people > 0))
    in_home = household_total_over_families(benunit, 1, site) > 0
    people = where(
        people > 0, people, benunit.sum(person("is_claimant_or_partner", period))
    )
    total = household_total_over_families(benunit, amounts, owes)
    bill = benunit.household("rent", period)
    # Parts entered to the nearest penny can pass the bill by half a penny each.
    rounding = household_total_over_families(benunit, 1, owes) / 2
    one_bill = (bill > 0) & (np.rint(total) > np.rint(exact_pence(bill)) + rounding)
    all_people = household_total_over_families(benunit, people, owes)
    share = bill * people / max_(1, all_people)
    return in_home, where(owes & one_bill, share, direct)


def _direct_rent(benunit, period, uc_listed=None):
    """Each family's rent beyond what its members pay the householder, and the
    part of that lodging that the claim covers, both as recorded."""
    gross = recorded_family_rent(benunit, period)
    lodging, covered = _lodging_rent(benunit, period, gross, uc_listed)
    # The head's family cannot add a member's payment to the head to
    # its own rent. Other families' independent bills stay separate.
    internal = benunit.sum(
        add(benunit.members, period, ["rent_paid_as_boarder", "rent_paid_as_lodger"])
    )
    head_family = benunit("benunit_contains_household_head", period)
    direct = gross - lodging - head_family * min_(max_(0, gross), max_(0, internal))
    return direct, covered


def site_payment_pence(benunit, period):
    """In a home with an owner's site or mooring payment, how many pence of it
    each liable family owes, for dividing a non-dependant deduction in the
    proportions of the payment (HB reg 74(5)). The second value marks the
    families in homes where some family owes an amount."""
    if not has_owner_site_payment(benunit, period).any():
        return np.zeros(benunit.count), np.zeros(benunit.count, dtype=bool)
    direct, _ = _direct_rent(benunit, period)
    in_home, amount = site_payment_owed(benunit, period, direct)
    liable = benunit.any(liable_for_rent_or_site(benunit.members, period))
    pence = np.rint(exact_pence(max_(0, amount))) * (in_home & liable)
    return pence, household_total_over_families(benunit, pence, in_home) > 0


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
    return liable_for_rent_or_site(person, period) | commercial_payer_to_householder(
        person, period
    )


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


def owner_lodges_with_householder(benunit, period):
    """Families that owe a site or mooring payment and also pay the householder
    as boarders or lodgers on a commercial basis. The person they pay, and that
    person's household, are not their non-dependants (HB reg 3(2)(e)(ii)-(iii),
    UC Sch 4 para 9(2)(e)), so, like any lodger, they bear no deduction. Rent
    owed to a close relative or on other terms is no liability under HB reg 9
    or UC Sch 2 para 5, so it leaves nobody out."""
    owes = owes_site_payment(benunit, period)
    if not owes.any():
        return owes
    pays = benunit.any(hb_commercial_payer(benunit.members, period))
    return owes & pays & ~benunit("benunit_contains_household_head", period)


def joint_tenant_outside_hb_family(person, period):
    """HB reg 13D(12) leaves out a joint tenant only if they are "not a member
    of the claimant's household". The claimant's child or young person is a
    member, even with their name on the tenancy.
    """
    return (
        liable_for_rent_or_site(person, period)
        & ~person("is_claimant_or_partner", period)
        & ~person("is_child_or_young_person_for_housing_benefit", period)
    )


def hb_tenant_other_than_householder(person, period, *, claimants_only=True):
    """HB reg 3(2)(e)(i) excludes the person paid and their partner."""
    claimant = person("is_claimant_or_partner", period)
    head = person("is_resolved_household_head", period)
    host = head | (claimant & person.benunit.any(head & claimant))
    other = liable_for_rent_or_site(person, period) & ~host
    return other & claimant if claimants_only else other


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
    if housing_benefit:
        liable = liable_for_rent_or_site(person, period)
        sharer = hb_tenant_other_than_householder(person, period)
        # HB reg 3(2)(a). A tenant's own partner belongs to their claim.
        claimant = person("is_claimant_or_partner", period)
        liable = liable | (claimant & person.benunit.any(claimant & liable))
    else:
        liable = person("is_liable_for_household_rent", period)
        sharer = shares_rent_with_head(person.benunit, period)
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
        & ~liable_for_rent_or_site(person, period)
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


def direct_rent_weights(benunit, period, *, uc_listed=None):
    """Return claim and family weights, completeness and each tenant's weight.

    UC Sch 4 paras 24 and 35 count tenants. HB regs 12B(4) and 74(5)
    follow payments across families when they account for the bill.
    Otherwise keep any breakdown within a family. A single amount can
    stand for an unsplit bill.
    """
    person = benunit.members
    liable = liable_for_rent_or_site(person, period)
    if uc_listed is not None:
        claimant = person("is_uc_assessed_claimant", period)
        listed = uc_listed
        weights = liable
        complete = False
    else:
        listed = claimant = person("is_claimant_or_partner", period)
        net, _, accounted_for = personal_rent_amounts(person, period)
        amounts = net * liable
        complete = benunit.any(accounted_for & (person.household.sum(amounts > 0) >= 2))
        split = complete | (benunit.sum(amounts > 0) >= 2)
        weights = where(benunit.project(split), amounts, liable)
    # Another family can have its own bill without sharing the head's
    # tenancy. Its claimant and partner owe that bill in full.
    payer = person("pays_rent_to_householder", period)
    own_bill = (
        ~benunit.any(liable)
        & ~benunit("benunit_contains_household_head", period)
        & benunit("benunit_is_rent_liable", period)
        & benunit.any(claimant)
        & (
            ~benunit.any(payer)
            | (
                recorded_family_rent(benunit, period)
                > benunit.sum(payer * recorded_personal_rent(person, period))
            )
            | (benunit("share_of_household_rent", period) > 0)
        )
    )
    return (
        benunit.sum(weights * listed) + own_bill,
        benunit.sum(weights) + own_bill,
        complete,
        weights,
    )


def claim_share_of_direct_rent(benunit, period, *, uc_listed=None):
    """Fraction of the family's direct rent owed by the claim."""
    claim, family, _, _ = direct_rent_weights(benunit, period, uc_listed=uc_listed)
    return claim / where(family > 0, family, 1)


def _lodging_rent(benunit, period, gross, uc_listed):
    """Return the family's lodging bill and the amount covered by this claim."""
    person = benunit.members
    payer = person("pays_rent_to_householder", period)
    if not payer.any():
        return 0, 0
    landlord_rent, personal = householder_rent_pence(benunit, period)
    total = benunit.sum(personal * payer)
    # HB regs 8 and 12B(4), UC reg 25. A payment identifies the payer
    # even when the agreement type is unknown. Reserve the tenant family's
    # landlord rent and treat the whole balance as lodging, including arrears.
    # A family outside the tenancy can owe its own bill alongside another
    # adult's lodging payment.
    tenant = benunit.any(liable_for_rent_or_site(person, period)) | (
        benunit("share_of_household_rent", period) > 0
    )
    balance_due = tenant | benunit.any(payer & person("is_claimant_or_partner", period))
    excess = max_(0, exact_pence(gross) - landlord_rent) * benunit.any(payer)
    lodging = where(balance_due | (total == 0), max_(total, excess), total)
    lodging = min_(gross, lodging / 100)
    # The household head's own family owes no lodging. A member's payment
    # to the head is the head's income, and the caller takes it off the
    # family's rent as `internal`.
    lodging = where(benunit("benunit_contains_household_head", period), 0, lodging)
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
    """Apply the claim's share to direct rent and add its eligible lodging.

    Every amount here is as recorded. The contributed change to rents raises
    the result."""
    direct, covered = _direct_rent(benunit, period, uc_listed)
    person = benunit.members
    liable = liable_for_rent_or_site(person, period)
    bill = benunit.household("rent", period)
    tenant_family = benunit.any(liable) | (
        benunit("share_of_household_rent", period) > 0
    )
    head_family = benunit("benunit_contains_household_head", period)
    pays_for_site, site_payment = site_payment_owed(benunit, period, direct)
    # HB reg 12B(4). Even if families report overlapping amounts,
    # their direct shares cannot exceed the bill between them.
    total = household_total_over_families(benunit, max_(0, direct), tenant_family)
    direct = where(
        tenant_family & (bill > 0) & (total > bill),
        direct * bill / where(total > 0, total, 1),
        direct,
    )
    if uc_listed is not None:
        # UC Sch 4 paras 24(4) and 35(4) divide one bill by everyone
        # liable, even if tenants in different families pay unequal amounts.
        # A supplied positive family share is part of this same bill,
        # even if the survey did not flag the family as a sharer.
        unnamed = (
            ~benunit.any(liable)
            & ~head_family
            & tenant_family
            & benunit("benunit_is_rent_liable", period)
        )
        liable = liable | (
            benunit.project(unnamed) & person("is_uc_assessed_claimant", period)
        )
        tenants = benunit.sum(liable)
        all_tenants = benunit.max(person.household.sum(liable))
        direct = where(
            (tenants > 0) & (all_tenants > tenants) & (bill > 0),
            bill * tenants / max_(1, all_tenants),
            direct,
        )
    direct = where(pays_for_site, site_payment, direct)
    share = claim_share_of_direct_rent(benunit, period, uc_listed=uc_listed)
    return (direct * share + covered) * rent_multiplier(benunit, period)


def householder_housing_claim_allowed(benunit, period, rent_variable, barred=None):
    if barred is None:
        barred = hb_excluded_householder_rent(benunit.members, period)
    return ~(benunit.any(barred) & (benunit(rent_variable, period) <= 0))
