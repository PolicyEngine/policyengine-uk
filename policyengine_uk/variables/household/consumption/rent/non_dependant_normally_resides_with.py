from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_pence, lower_bound, upper_bound
from policyengine_uk.utils.state_pension import split_amount_rows
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_joint_liability_share import (
    holds_interest_in_the_home,
    joint_liability_part,
    shares_council_tax_with_head,
)
from policyengine_uk.variables.household.consumption.rent.liable_for_share_of_household_rent import (
    shares_rent_with_head,
)
from policyengine_uk.variables.household.income._householder_rent import (
    direct_rent_weights,
    hb_tenant_other_than_householder,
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
        "This input records which joint occupiers a family of non-dependants "
        "normally lives with. The default is every joint occupier for the whole "
        "year. If residence changes, calculate each spell with its own "
        "residence and combine the awards for the weeks covered. Select "
        "HOUSEHOLD_HEAD_FAMILY for the head’s family alone or "
        "OTHER_JOINT_OCCUPIERS for all the other families sharing the bill. "
        "Housing Benefit uses rent liability. Council Tax Reduction uses "
        "council tax liability, including joint owners and independent tenants. "
        "If nobody else shares that bill, OTHER_JOINT_OCCUPIERS means the "
        "families who share the rent, or have an interest in the home, without "
        "being liable for the council tax, such as a student. If there are none, "
        "all three values mean the head’s family. An excluded student still "
        "counts as a host. If the family lives only with people who are excluded "
        "or not liable, nobody bears a deduction. "
        "For a commercial lodger paying the household head, this input "
        "identifies which other occupiers the lodger lives with. Universal "
        "Credit counts a non-dependant in only one claim "
        "(uc_non_dependant_claim) and ignores this input."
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
    """Determine residence before checking who can bear the deduction.

    Housing Benefit counts the head's family only if it contains a tenant
    (HB reg 3(4)). For Council Tax Reduction, an excluded student who shares
    liability is still a host under Merton para 9(1). Otherwise
    OTHER_JOINT_OCCUPIERS would fall back to the head when the student
    is the only other occupier.
    """
    head_family = benunit("benunit_contains_household_head", period)
    if rent_liable is not None:
        sharers = rent_liable & ~head_family
        head_family = rent_liable & head_family
    elif sharers is None:
        sharers = shares_rent_with_head(benunit, period)
    has_sharers = benunit.any(benunit.members.household.any(benunit.project(sharers)))
    return head_family, sharers, has_sharers


def rent_shared_with_another_family(benunit, period, rent_liable=None, *, sharers=None):
    """Whether another family shares the rent, using the survey flag by default."""
    _, _, has_sharers = _joint_occupier_families(
        benunit, period, sharers=sharers, rent_liable=rent_liable
    )
    return has_sharers


def _joint_occupiers_by_residence(benunit, period, *, sharers=None, rent_liable=None):
    """Pairs of (residence value, whether each family is one of the joint
    occupiers a non-dependant with that value normally resides with)."""
    values = NonDependantResidence
    head_family, sharer, has_sharers = _joint_occupier_families(
        benunit, period, sharers=sharers, rent_liable=rent_liable
    )
    return (
        (values.EVERY_JOINT_OCCUPIER, head_family | sharer),
        (values.HOUSEHOLD_HEAD_FAMILY, head_family),
        (values.OTHER_JOINT_OCCUPIERS, where(has_sharers, sharer, head_family)),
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
    liable = benunit.any(person("is_liable_for_household_rent", period))
    source = non_dependant * ~benunit.project(liable)
    count = 0
    for value, joint_occupier in _joint_occupiers_by_residence(
        benunit, period, rent_liable=liable
    ):
        in_household = benunit.max(person.household.sum(source * (residence == value)))
        count = count + joint_occupier * in_household
    return count


def resides_with_every_joint_occupier(
    benunit, period, *, sharers=None, rent_liable=None
):
    """Whether the deduction is shared by all joint occupiers.

    For Council Tax Reduction each family's residence input also applies
    to its own non-dependants. Housing Benefit treats members of the joint
    occupiers' own benefit units as living with all of them.
    """
    person = benunit.members
    residence = person.benunit("non_dependant_normally_resides_with", period)
    head_family, sharer, has_sharers = _joint_occupier_families(
        benunit, period, sharers=sharers, rent_liable=rent_liable
    )
    every = (
        residence == NonDependantResidence.EVERY_JOINT_OCCUPIER
    ) | ~benunit.project(has_sharers)
    if sharers is None:
        return every | benunit.project(head_family | sharer)
    return every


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

    A family that is the only host bears the whole deduction. Otherwise
    joint_liability_part counts the hosts who share it (SI 2012/2885
    Sch 1 para 8(5), Merton para 30(5) and Oxford para 45).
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


def lives_only_with_occupier_not_liable_for_council_tax(person, period):
    """Whether OTHER_JOINT_OCCUPIERS names people who share the home, but
    not the council tax, with the head's family. LGFA 1992 s 6(4) can take a
    student out of liability, and s 6(5) a tenant under 18. They have no
    reduction to deduct from, and the non-dependant doesn't reside with the
    head's family (SI 2012/2885 reg 9(1))."""
    residence = person.benunit("non_dependant_normally_resides_with", period)
    others_only = residence == NonDependantResidence.OTHER_JOINT_OCCUPIERS
    if not others_only.any():
        return others_only
    occupier = ~person.benunit("benunit_contains_household_head", period) & (
        person("is_liable_for_household_rent", period)
        | holds_interest_in_the_home(person, period)
    )
    # The occupiers and their partners do live with the head's family.
    claimant = person("is_claimant_or_partner", period)
    occupier_family = occupier | (claimant & person.benunit.any(occupier & claimant))
    return (
        others_only
        & ~occupier_family
        & person.household.any(occupier)
        & ~person.household.any(shares_council_tax_with_head(person, period))
    )


def council_tax_reduction_young_person_deductions(benunit, period, amounts, sharers):
    """For each family, its part of the deductions for the young people of
    other families who can claim (``amounts``, one per person).

    A young person is a non-dependant of the liable people they live with
    outside their own family, and only those share the deduction (SI 2012/2885
    reg 9(2)(a) and Sch 1 para 8(5)(c)). That differs between two young people
    in one home, so this takes one person in each household at a time."""
    person = benunit.members
    total = np.zeros(benunit.count)
    place = person.household.members_position
    claimant = person("is_claimant_or_partner", period)
    residence = person.benunit("non_dependant_normally_resides_with", period)
    for position in np.unique(place[amounts > 0]):
        one = amounts * (place == position)
        own_unit = benunit.any(one > 0)
        own_family = benunit.project(own_unit) & claimant
        for value, joint_occupier in _joint_occupiers_by_residence(
            benunit, period, sharers=sharers
        ):
            pool = benunit.max(person.household.sum(one * (residence == value)))
            if pool.any():
                hosts = benunit.project(joint_occupier) & ~own_family
                part = joint_liability_part(benunit, period, hosts)
                total = total + (joint_occupier & ~own_unit) * part * pool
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
    the non-dependant lives with. Without a breakdown use family shares,
    or the numbers liable where those shares sum to zero. Round each part
    to the nearest penny a week, half up, before adding them."""
    person = benunit.members
    share = benunit("share_of_household_rent", period)
    liable = person("is_liable_for_household_rent", period)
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

    def payment_share(amounts, fraction, occupiers):
        total = household_total_over_families(benunit, family, occupiers)
        known = complete & (total > 0)
        return (
            amounts,
            where(known, claim * occupiers, fraction * base_claim),
            where(known, total, max_(base_family, 1)),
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

        def payment(tenants):
            weight = benunit.sum(weights * tenants)
            return where(complete, weight, rent * weight / max_(family, 1))

        total = household_total_over_families(benunit, payment(other), tenant_family)
        part = payment(other & claimant)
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
