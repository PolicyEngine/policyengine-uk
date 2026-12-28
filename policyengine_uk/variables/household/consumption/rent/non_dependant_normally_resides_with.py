from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_pence, lower_bound, upper_bound
from policyengine_uk.utils.state_pension import split_amount_rows
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_joint_liability_share import (
    joint_liability_part,
)
from policyengine_uk.variables.household.consumption.rent._site_payment import (
    liable_for_rent_or_site,
)
from policyengine_uk.variables.household.consumption.rent.liable_for_share_of_household_rent import (
    shares_rent_with_head,
)
from policyengine_uk.variables.household.income._householder_rent import (
    direct_rent_weights,
    hb_tenant_other_than_householder,
    owner_lodges_with_householder,
    site_payment_pence,
)
from policyengine_uk.variables.household.income.pays_rent_to_householder import (
    household_total_over_families,
    personal_rent_amounts,
)


class NonDependantResidence(Enum):
    EVERY_JOINT_OCCUPIER = "Every family liable for the household's rent"
    HOUSEHOLD_HEAD_FAMILY = "The household head's family only"
    OTHER_JOINT_OCCUPIERS = (
        "The families sharing the household's rent with the household head's "
        "family only"
    )


class non_dependant_normally_resides_with(Variable):
    value_type = Enum
    possible_values = NonDependantResidence
    default_value = NonDependantResidence.EVERY_JOINT_OCCUPIER
    entity = BenUnit
    label = "Joint occupiers this family's non-dependants normally reside with"
    documentation = (
        "For a family of non-dependants in a household whose rent is shared "
        "by joint occupiers (joint tenants and other sharers of the rent), "
        "which of those joint occupiers the family normally resides with for "
        "Housing Benefit and Council Tax Reduction. This is a question of "
        "fact. A non-dependant who lives with all of them, such as a friend "
        "of two joint tenants, is each one's non-dependant: they count in "
        "each joint tenant's size criteria and their deduction is apportioned "
        "between them. One who lives with only one joint tenant, such as that "
        "tenant's sister, counts only for that tenant, who bears the whole "
        "deduction. The default is every joint occupier for the whole year. "
        "If residence changes, calculate each spell with its own residence "
        "and combine the awards for the weeks covered. With more than one "
        "family sharing the rent with the household head's family, the third "
        "value covers all of those families together. Council Tax Reduction "
        "includes an adult who independently shares the tenancy in the "
        "group for their benefit unit. Where no family shares "
        "the rent, every value means the household head's family. This input "
        "also applies to boarders and lodgers whom the close-relative or "
        "noncommercial agreement rules treat as non-dependants, and to "
        "non-paying members of a lodger's family. For HB and Council Tax Reduction "
        "it also identifies other joint tenants a known commercial lodger "
        "resides with when the household head receives the rent. Universal Credit does "
        "not use this input because a "
        "non-dependant counts in one Universal Credit claim only (see "
        "uc_non_dependants_counted)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/9",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/8",
        "https://assets.publishing.service.gov.uk/media/5a758238ed915d6faf2b38a2/lha-guidance-manual.pdf#page=33",
    )


def _joint_occupier_families(benunit, period, *, sharers=None, rent_liable=None):
    """HB counts families with a tenant, including the head's only if liable
    (HB reg 3(4)). CTR supplies the other families sharing liability after
    student exclusions (SI 2012/2885 Sch 1 para 7(5))."""
    head_family = benunit("benunit_contains_household_head", period)
    if rent_liable is not None:
        sharers = rent_liable & ~head_family
        head_family = rent_liable & head_family
    elif sharers is None:
        sharers = shares_rent_with_head(benunit, period)
    rent_is_shared = benunit.any(
        benunit.members.household.any(benunit.project(sharers))
    )
    return head_family, sharers, rent_is_shared


def rent_shared_with_another_family(benunit, period, rent_liable=None, *, sharers=None):
    """Whether another family shares the rent, using the survey flag by default."""
    _, _, rent_is_shared = _joint_occupier_families(
        benunit, period, sharers=sharers, rent_liable=rent_liable
    )
    return rent_is_shared


def _joint_occupiers_by_residence(benunit, period, *, sharers=None, rent_liable=None):
    """Pairs of (residence value, whether each family is one of the joint
    occupiers a non-dependant with that value normally resides with)."""
    values = NonDependantResidence
    head_family, sharer, rent_is_shared = _joint_occupier_families(
        benunit, period, sharers=sharers, rent_liable=rent_liable
    )
    return (
        (values.EVERY_JOINT_OCCUPIER, head_family | sharer),
        (values.HOUSEHOLD_HEAD_FAMILY, head_family),
        (values.OTHER_JOINT_OCCUPIERS, where(rent_is_shared, sharer, head_family)),
    )


def outside_joint_occupiers(benunit, period):
    """Whether each person is outside every family liable for the household's
    rent (the household head's family and the sharers). A joint occupier is
    never a non-dependant of itself or of another joint occupier (HB Regs
    2006 reg 3(2)(a), (d); SI 2012/2885 reg 9(2)(a), (d)), whatever its own
    rent. A non-dependant within a joint occupier's own benefit unit, such as
    an adult son, is not outside: the deduction formulas count him for every
    joint occupier, and the size criteria in his own family."""
    person = benunit.members
    head_family = person.benunit("benunit_contains_household_head", period)
    return ~head_family & ~shares_rent_with_head(person.benunit, period)


def non_dependants_residing_with(benunit, period, non_dependant):
    """For each family, the sum of ``non_dependant`` (a count or weight for
    each member of a non-dependant family, zero for anyone else) over the
    household's people who normally reside with it under
    non_dependant_normally_resides_with. Members of the joint occupiers'
    families are never counted."""
    person = benunit.members
    residence = person.benunit("non_dependant_normally_resides_with", period)
    # HB reg 3(4). Use the actual tenants even where the head is not
    # liable. Council Tax Reduction has its own joint occupiers below.
    liable = benunit.any(liable_for_rent_or_site(person, period))
    source = non_dependant * ~benunit.project(liable)
    count = 0
    for value, joint_occupier in _joint_occupiers_by_residence(
        benunit, period, rent_liable=liable
    ):
        in_household = benunit.max(person.household.sum(source * (residence == value)))
        count = count + joint_occupier * in_household
    return count * ~owner_lodges_with_householder(benunit, period)


def resides_with_every_joint_occupier(
    benunit, period, sharers=None, *, rent_liable=None
):
    """Whether each person, if a non-dependant, is every joint occupier's:
    a member of a joint occupier's own family (such as an adult son in its
    benefit unit), a member of another family that normally resides with
    every joint occupier (non_dependant_normally_resides_with, the default),
    or anyone where no family other than the household head's shares the
    rent, when every value means the head's family. The deduction formulas
    apportion such a non-dependant as they did before the input existed: by
    the family's share of the rent for Housing Benefit
    (share_of_household_rent) and its joint liability share for Council Tax
    Reduction (council_tax_reduction_joint_liability_share)."""
    person = benunit.members
    residence = person.benunit("non_dependant_normally_resides_with", period)
    head_family, sharer, rent_is_shared = _joint_occupier_families(
        benunit, period, sharers=sharers, rent_liable=rent_liable
    )
    return benunit.project(head_family | sharer | ~rent_is_shared) | (
        residence == NonDependantResidence.EVERY_JOINT_OCCUPIER
    )


def _deductions_by_residence(
    benunit, period, deductions, other_only, *, sharers=None, rent_liable=None
):
    """Pairs of (whether each family is one of the joint occupiers, one amount
    per person that those joint occupiers bear between them), for the
    non-dependants who normally reside with only some of the joint occupiers.

    ``deductions`` has one amount per person, zero for anyone who is not a
    non-dependant. Amounts on people for whom resides_with_every_joint_occupier
    holds are left out. ``other_only`` is an additional amount per person for
    the other joint occupiers alone, even where the person also lives with the
    head."""
    residence = benunit.members.benunit("non_dependant_normally_resides_with", period)
    source = deductions * ~resides_with_every_joint_occupier(
        benunit, period, sharers=sharers, rent_liable=rent_liable
    )
    values = NonDependantResidence
    for value, joint_occupier in _joint_occupiers_by_residence(
        benunit, period, sharers=sharers, rent_liable=rent_liable
    ):
        if value == values.EVERY_JOINT_OCCUPIER:
            continue
        amounts = source * (residence == value)
        if value == values.OTHER_JOINT_OCCUPIERS:
            amounts = amounts + other_only
        yield joint_occupier, amounts


def _liable_people(benunit, liable, joint_occupier):
    """The household's ``liable`` people in the families marked by
    ``joint_occupier``."""
    person = benunit.members
    return benunit.max(person.household.sum(liable & benunit.project(joint_occupier)))


def council_tax_reduction_deductions_by_residence(
    benunit, period, deductions, other_only, sharers
):
    """For each family, its part of the Council Tax Reduction deductions for
    the household's non-dependants who normally reside with only some of the
    joint occupiers (see _deductions_by_residence), each split between the
    joint occupiers the non-dependant normally resides with.

    Each part is one over the number of people liable for the council tax
    among them (SI 2012/2885 Sch 1 para 8(5)), counted as
    council_tax_reduction_joint_liability_share counts them (see
    council_tax_reduction_liable_person; students excluded from the scheme
    are left out), and the whole where only the applicant and partner are
    liable. A family that is a non-dependant's only host, a couple included,
    bears the whole deduction (HB Guidance Manual A5 para 5.622): the model
    cannot tell whether both partners are named tenants liable under LGFA 1992
    s.6 (when the literal para 8(5) would split it between them) or liable
    only as spouses (s.9).
    """
    person = benunit.members
    total = 0
    # A commercial lodger living with everyone pays only the head. An
    # independent tenant in the head's unit still shares this deduction.
    if other_only.any():
        residence = person.benunit("non_dependant_normally_resides_with", period)
        lodgers = other_only * (residence == NonDependantResidence.EVERY_JOINT_OCCUPIER)
        other_only = other_only - lodgers
        in_head_unit = person.benunit("benunit_contains_household_head", period)
        applicant = person("is_council_tax_reduction_applicant_or_partner", period)
        hosts = benunit.project(sharers) | (in_head_unit & ~applicant)
        pool = benunit.max(person.household.sum(lodgers))
        total = sharers * joint_liability_part(benunit, period, hosts) * pool
    for joint_occupier, amounts in _deductions_by_residence(
        benunit, period, deductions, other_only, sharers=sharers
    ):
        part = joint_liability_part(benunit, period, benunit.project(joint_occupier))
        pool = benunit.max(person.household.sum(amounts))
        total = total + joint_occupier * part * pool
    return total


def _hb_rent_weights(benunit, period, tenants, base):
    """Use entered family totals only for a complete split of one tenancy."""
    claim, family, complete, weights = base
    gross = benunit("benunit_rent", period)
    if not is_supplied_input(benunit, "benunit_rent", period, gross):
        return base

    entered = split_amount_rows(benunit, "benunit_rent", period, gross)
    _, paid, _ = personal_rent_amounts(benunit.members, period)
    direct = exact_pence(gross) - benunit.sum(paid)
    bill = exact_pence(benunit.household("rent", period))
    valid = tenants & entered & (direct >= 0)
    use = (
        ~complete
        & tenants
        & (bill > 0)
        & (household_total_over_families(benunit, valid, tenants) >= 2)
        & (household_total_over_families(benunit, ~valid, tenants) == 0)
        & (household_total_over_families(benunit, direct, tenants) == bill)
    )
    # Keep the split within each family, including tenants outside the claim.
    scale = where(use, direct / max_(family, 1), 1)
    return (
        claim * scale,
        where(use, direct, family),
        complete | use,
        weights * benunit.project(scale),
    )


def housing_benefit_deductions_by_share(benunit, period, deductions, other_only):
    """For each family, its part of the Housing Benefit deductions for the
    household's non-dependants (``deductions`` and ``other_only``, as for
    _deductions_by_residence), by the joint occupiers' shares of the rent (HB
    reg 74(5)).

    Use the claimants' rent over all payments by the joint occupiers
    the non-dependant lives with, or their parts of an owner's site or
    mooring payment, including nothing. Without a breakdown use family shares,
    or the numbers liable where those shares sum to zero. Round each part
    to the nearest penny a week, half up, before adding them."""
    person = benunit.members
    share = benunit("share_of_household_rent", period)
    liable = liable_for_rent_or_site(person, period)
    tenant_family = benunit.any(liable)
    every = resides_with_every_joint_occupier(
        benunit, period, rent_liable=tenant_family
    )
    # The shares are 32-bit numbers. Use the most they allow, so as not to
    # round an exact half penny down.
    parts = [
        (deductions * every, min_(upper_bound(share), 1) * (share > 0), tenant_family)
    ]
    for joint_occupier, amounts in _deductions_by_residence(
        benunit, period, deductions, 0, rent_liable=tenant_family
    ):
        share_of_joint_occupiers = household_total_over_families(
            benunit, share, joint_occupier
        )
        weight = where(share_of_joint_occupiers > 0, share, benunit.sum(liable))
        others = household_total_over_families(
            benunit, lower_bound(weight), joint_occupier
        ) - joint_occupier * lower_bound(weight)
        borne = (share_of_joint_occupiers > 0) | (
            _liable_people(benunit, liable, joint_occupier) > 0
        )
        # The most the family's part can be: its highest weight beside the
        # lowest of the others'.
        highest = upper_bound(weight) / where(borne, upper_bound(weight) + others, 1)
        parts.append(
            (amounts, joint_occupier * borne * (weight > 0) * highest, joint_occupier)
        )
    # HB reg 74(5). A tenant outside the claim still contributes to
    # the denominator. Keep the rents in pence until the weekly charge
    # has been multiplied by the claimant's payment.
    # Keep the original weights if the hosts together pay no direct rent.
    base = direct_rent_weights(benunit, period)
    base_claim, base_family, base_complete, base_weights = base
    claim, family, complete, weights = _hb_rent_weights(
        benunit, period, tenant_family, base
    )
    # Families in a home with an owner's site or mooring payment report what
    # each owes, including nothing. Keep the claim's part within a family.
    site_pence, pays_for_site = site_payment_pence(benunit, period)
    # An owner who lodges with the householder bears none of a deduction, so
    # the other owners bear it all.
    bears = ~owner_lodges_with_householder(benunit, period)
    site_pence = site_pence * bears
    claim_pence = site_pence * base_claim / where(base_family > 0, base_family, 1)

    def payment_share(amounts, fraction, occupiers):
        total = household_total_over_families(benunit, family, occupiers)
        known = complete & (total > 0)
        numerator = where(known, claim * occupiers, fraction * base_claim)
        denominator = where(known, total, max_(base_family, 1))
        site_total = household_total_over_families(benunit, site_pence, occupiers)
        by_payment = pays_for_site & (site_total > 0)
        return (
            amounts,
            bears * where(by_payment, claim_pence * occupiers, numerator),
            where(by_payment, site_total, denominator),
        )

    parts = [payment_share(*part) for part in parts]
    if other_only.any():
        # HB regs 3(2)(e)(i) and 74(5). Exclude the host and their partner,
        # but keep the rent of every other tenant, even outside a claim.
        other = hb_tenant_other_than_householder(person, period, claimants_only=False)
        claimant = person("is_claimant_or_partner", period)
        bill = benunit.household("rent", period)
        # Multiply in 64 bits and recover each rent to the nearest penny.
        # A 32-bit product can move a half penny below the rounding threshold.
        rent = where(
            bill > 0, np.rint(share.astype(np.float64) * exact_pence(bill)), share
        )

        # If the other tenants pay only for lodging, their direct rents
        # cannot split the deduction. Keep their original weights.
        no_direct_rent = (
            household_total_over_families(
                benunit, benunit.sum(weights * other), tenant_family
            )
            == 0
        )
        weights = where(benunit.project(no_direct_rent), base_weights, weights)
        complete = where(no_direct_rent, base_complete, complete)
        family = where(no_direct_rent, base_family, family)

        rent = where(pays_for_site, site_pence, rent)

        def payment(tenants):
            weight = benunit.sum(weights * tenants)
            return where(
                complete & ~pays_for_site, weight, rent * weight / max_(family, 1)
            )

        total = household_total_over_families(benunit, payment(other), tenant_family)
        part = bears * payment(other & claimant)
        parts.append((other_only, part, where(total > 0, total, 1)))
    return _sum_of_rounded_shares(benunit, parts)


def _sum_of_rounded_shares(benunit, parts):
    """Each family's share of each person's amounts, to the nearest penny a
    week, added up in 64 bits.

    Each part gives an annual amount per person and the numerator and
    denominator of each family's share. For one deduction, add the
    shares before rounding. A family that bears a whole deduction has nothing
    apportioned, so its amount is not rounded."""
    household = benunit.members.household
    position = household.members_position
    total = np.zeros(benunit.count)
    for place in np.unique(position[sum(amounts != 0 for amounts, _, _ in parts) > 0]):
        whole, numerator, denominator, apportioned = 0, 0, 1, False
        for amounts, part, total_rent in parts:
            amount = benunit.max(household.sum(where(position == place, amounts, 0)))
            whole = whole + amount * (part == total_rent)
            divisor = where(amount > 0, total_rent, 1)
            numerator = numerator * divisor + _weekly_pence(amount) * part * denominator
            denominator = denominator * divisor
            apportioned = apportioned | (
                (amount > 0) & (part > 0) & (part < total_rent)
            )
        pence = np.floor_divide(2 * numerator + denominator, 2 * denominator)
        rounded = pence * WEEKS_IN_YEAR / 100
        total = total + where(apportioned, rounded, whole)
    return total


def _weekly_pence(deduction):
    """The most an annual deduction can be in pence a week. The regulations
    set whole pence, so use those where they give the same 32-bit amount. A
    projected or reformed deduction need not be whole pence."""
    whole = np.round(deduction * 100 / WEEKS_IN_YEAR)
    annual = (whole * WEEKS_IN_YEAR / 100).astype(np.float32)
    return where(
        annual == deduction.astype(np.float32),
        whole,
        upper_bound(deduction) * 100 / WEEKS_IN_YEAR,
    )
