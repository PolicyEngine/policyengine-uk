from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import lower_bound, upper_bound
from policyengine_uk.variables.household.income._householder_rent import (
    claim_share_of_direct_rent,
    hb_commercial_payer,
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
        "deduction. The default is every joint occupier. With more than one "
        "family sharing the rent with the household head's family, the third "
        "value covers all of those families together. Where no family shares "
        "the rent, every value means the household head's family. This input "
        "also applies to boarders and lodgers whom the close-relative or "
        "noncommercial agreement rules treat as non-dependants, to "
        "non-paying members of a lodger's family and, in Housing Benefit, to "
        "non-dependants in a joint tenant's own benefit unit. For Housing "
        "Benefit and Council Tax Reduction it also identifies other joint "
        "tenants a known commercial lodger resides with when the household "
        "head receives the rent. Universal Credit does not use this input "
        "because a non-dependant counts in one Universal Credit claim only "
        "(see uc_non_dependant_claim)."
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


def rent_shared_with_another_family(benunit, period, rent_liable=None):
    """HB uses the tenants themselves. CTR uses the survey sharer flag."""
    person = benunit.members
    liable = (
        benunit("liable_for_share_of_household_rent", period)
        if rent_liable is None
        else rent_liable
    )
    in_sharer_family = benunit.project(
        liable & ~benunit("benunit_contains_household_head", period)
    )
    return benunit.any(person.household.any(in_sharer_family))


def _joint_occupiers_by_residence(benunit, period, rent_liable=None):
    """Pairs of (residence value, whether each family is one of the joint
    occupiers a non-dependant with that value normally resides with)."""
    values = NonDependantResidence
    head_family = benunit("benunit_contains_household_head", period)
    if rent_liable is None:
        sharer = benunit("liable_for_share_of_household_rent", period) & ~head_family
    else:
        sharer = rent_liable & ~head_family
        head_family = rent_liable & head_family
    rent_is_shared = rent_shared_with_another_family(benunit, period, rent_liable)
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
    rent. Council Tax Reduction keeps in-unit non-dependants shared."""
    person = benunit.members
    head_family = person.benunit("benunit_contains_household_head", period)
    sharer = person.benunit("liable_for_share_of_household_rent", period)
    return ~head_family & ~sharer


def _household_total_over_families(benunit, period, value, families):
    """For each family, the household total of a family-level ``value`` over
    the families marked by ``families``."""
    person = benunit.members
    on_head = person("is_benunit_head", period)
    return benunit.max(
        person.household.sum(on_head * benunit.project(value * families))
    )


def non_dependants_residing_with(benunit, period, non_dependant):
    """For each family, the sum of ``non_dependant`` (a count or weight for
    each member of a non-dependant family, zero for anyone else) over the
    household's people who normally reside with it under
    non_dependant_normally_resides_with. The caller selects the people,
    including non-dependants in a tenant's own benefit unit."""
    person = benunit.members
    residence = person.benunit("non_dependant_normally_resides_with", period)
    # HB reg 3(4). Use the actual tenants even where the head is not
    # liable. Council Tax Reduction has its own joint occupiers below.
    liable = benunit.any(person("is_liable_for_household_rent", period))
    count = 0
    for value, joint_occupier in _joint_occupiers_by_residence(benunit, period, liable):
        in_household = benunit.max(
            person.household.sum(non_dependant * (residence == value))
        )
        count = count + joint_occupier * in_household
    return count


def resides_with_every_joint_occupier(benunit, period, rent_liable=None):
    """Whether each person, if a non-dependant, is every joint occupier's:
    for Council Tax Reduction only, a member of a joint occupier's own
    benefit unit, and for both schemes, someone who normally resides with
    every joint occupier (non_dependant_normally_resides_with, the default),
    or anyone where no family other than the household head's shares the
    rent, when every value means the head's family. The deduction formulas
    apportion such a non-dependant as they did before the input existed: by
    the family's share of the rent for Housing Benefit
    (share_of_household_rent) and its joint liability share for Council Tax
    Reduction (council_tax_reduction_joint_liability_share)."""
    person = benunit.members
    residence = person.benunit("non_dependant_normally_resides_with", period)
    rent_is_shared = rent_shared_with_another_family(benunit, period, rent_liable)
    ctr_in_unit = rent_liable is None and ~outside_joint_occupiers(benunit, period)
    return (
        ctr_in_unit
        | (residence == NonDependantResidence.EVERY_JOINT_OCCUPIER)
        | ~benunit.project(rent_is_shared)
    )


def _deductions_by_residence(benunit, period, deductions, other_only, rent_liable=None):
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
        benunit, period, rent_liable
    )
    values = NonDependantResidence
    for value, joint_occupier in _joint_occupiers_by_residence(
        benunit, period, rent_liable
    ):
        if value == values.EVERY_JOINT_OCCUPIER:
            continue
        amounts = source * (residence == value)
        if value == values.OTHER_JOINT_OCCUPIERS:
            if rent_liable is not None:
                # HB reg 3(2)(a). Exclude each young commercial payer
                # only from their own family among the other tenants.
                person = benunit.members
                young = (other_only != 0) & person(
                    "is_child_or_young_person_for_legacy_benefits", period
                )
                position = person.household.members_position
                for place in np.unique(position[young]):
                    member = young & (position == place)
                    yield joint_occupier & ~benunit.any(member), other_only * member
                other_only = other_only * ~young
            amounts = amounts + other_only
        yield joint_occupier, amounts


def _liable_people(benunit, liable, joint_occupier):
    """The household's ``liable`` people in the families marked by
    ``joint_occupier``."""
    person = benunit.members
    return benunit.max(person.household.sum(liable & benunit.project(joint_occupier)))


def council_tax_reduction_deductions_by_residence(
    benunit, period, deductions, other_only
):
    """For each family, its part of the Council Tax Reduction deductions for
    the household's non-dependants who normally reside with only some of the
    joint occupiers (see _deductions_by_residence), each split between the
    joint occupiers the non-dependant normally resides with.

    Each part is one over the number of people liable for the council tax
    among them (SI 2012/2885 Sch 1 para 8(5)), counted as
    council_tax_reduction_joint_liability_share counts them (see
    council_tax_reduction_liable_person; students excluded from the scheme
    are left out), and the whole where only the family is liable. A family
    that is a non-dependant's only host, a couple included, bears the whole
    deduction (HB Guidance Manual A5 para 5.622): the model cannot tell
    whether both partners are named tenants liable under LGFA 1992 s.6 (when
    the literal para 8(5) would split it between them) or liable only as
    spouses (s.9).
    """
    person = benunit.members
    # The people council_tax_reduction_joint_liability_share divides by:
    # those liable for the council tax, less students excluded from the
    # scheme (SI 2012/2885 Sch 1 para 7(5)), the applicant always counted.
    liable = person("council_tax_reduction_liable_person", period)
    counted = liable & ~person("in_HE", period)
    applicant_is_student = benunit.sum(counted) == 0
    liable_in_family = benunit.sum(liable)
    total = 0
    for joint_occupier, amounts in _deductions_by_residence(
        benunit, period, deductions, other_only
    ):
        part = where(
            (liable_in_family > 0)
            & (_liable_people(benunit, liable, joint_occupier) > liable_in_family),
            1
            / max_(
                _liable_people(benunit, counted, joint_occupier) + applicant_is_student,
                1,
            ),
            1,
        )
        pool = benunit.max(person.household.sum(amounts))
        total = total + joint_occupier * part * pool
    return total


def housing_benefit_non_dependants_by_residence(
    benunit, period, tenant_family, values, other_only
):
    """Group non-dependant flags or deductions by the claims they count for.

    Return the values shared by all tenants and pairs of tenants and values
    for those who count for only some of them.
    """
    person = benunit.members
    # HB reg 3(2)(e)(ii)-(iii). A claimant or partner paying the head
    # commercially excludes the head and members of the head's household.
    # Reg 13D(12) counts occupiers separately for bedrooms.
    pays_head = tenant_family & benunit.any(
        person("is_claimant_or_partner", period) & hb_commercial_payer(person, period)
    )
    residence = person.benunit("non_dependant_normally_resides_with", period)
    landlord_household = (
        residence != NonDependantResidence.OTHER_JOINT_OCCUPIERS
    ) & person.household.any(benunit.project(pays_head))
    ordinary = values * ~landlord_household
    every = resides_with_every_joint_occupier(benunit, period, tenant_family)
    groups = list(
        _deductions_by_residence(benunit, period, ordinary, other_only, tenant_family)
    )
    if landlord_household.any():
        for value, tenants in _joint_occupiers_by_residence(
            benunit, period, tenant_family
        ):
            members = landlord_household & (residence == value)
            groups.append((tenants & ~pays_head, values * members))
    return ordinary * every, groups


def housing_benefit_deductions_by_share(benunit, period, deductions, other_only):
    """For each family, its part of the Housing Benefit deductions for the
    household's non-dependants (``deductions`` and ``other_only``, as for
    _deductions_by_residence), by the joint occupiers' shares of the rent (HB
    reg 74(5)).

    A non-dependant of every joint occupier is split by
    share_of_household_rent. For one of only some of them, each family's part
    is its share over the shares of all of those, or its people liable for the
    rent over theirs where those shares sum to zero. Round each family's part
    of each non-dependant's deduction to the nearest penny a week, half up,
    before adding them."""
    person = benunit.members
    share = benunit("share_of_household_rent", period)
    liable = person("is_liable_for_household_rent", period)
    tenant_family = benunit.any(liable)
    shared, groups = housing_benefit_non_dependants_by_residence(
        benunit, period, tenant_family, deductions, other_only
    )
    # The shares are 32-bit numbers. Use the most they allow, so as not to
    # round an exact half penny down.
    parts = [(shared, min_(upper_bound(share), 1) * (share > 0))]
    for joint_occupier, amounts in groups:
        share_of_joint_occupiers = _household_total_over_families(
            benunit, period, share, joint_occupier
        )
        weight = where(share_of_joint_occupiers > 0, share, benunit.sum(liable))
        others = _household_total_over_families(
            benunit, period, lower_bound(weight), joint_occupier
        ) - joint_occupier * lower_bound(weight)
        borne = (share_of_joint_occupiers > 0) | (
            _liable_people(benunit, liable, joint_occupier) > 0
        )
        # The most the family's part can be: its highest weight beside the
        # lowest of the others'.
        highest = upper_bound(weight) / where(borne, upper_bound(weight) + others, 1)
        parts.append((amounts, joint_occupier * borne * (weight > 0) * highest))
    # Reg 74(5). The family can include another joint tenant outside
    # the claim. Apply both shares before rounding each weekly deduction.
    claim = claim_share_of_direct_rent(benunit, period)
    return _sum_of_rounded_shares(
        benunit, [(amounts, share * claim) for amounts, share in parts]
    )


def _sum_of_rounded_shares(benunit, parts):
    """Each family's share of each person's amounts, to the nearest penny a
    week, added up in 64 bits.

    ``parts`` pairs one annual amount per person with the share of it each
    family bears. A person's amounts are for one deduction, so add their
    shares before rounding. A family that bears a whole deduction has nothing
    apportioned, so its amount is not rounded."""
    household = benunit.members.household
    position = household.members_position
    total = np.zeros(benunit.count)
    for place in np.unique(position[sum(amounts != 0 for amounts, _ in parts) > 0]):
        whole, weekly_pence, apportioned = 0, 0, False
        for amounts, share in parts:
            amount = benunit.max(household.sum(where(position == place, amounts, 0)))
            whole = whole + amount * share
            weekly_pence = weekly_pence + _weekly_pence(amount) * share
            apportioned = apportioned | ((amount > 0) & (share > 0) & (share < 1))
        rounded = np.floor(weekly_pence + 0.5) * WEEKS_IN_YEAR / 100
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
