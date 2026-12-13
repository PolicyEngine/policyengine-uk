from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import lower_bound, upper_bound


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
        "the rent, every value means the household head's family. A boarder "
        "or lodger who pays the householder is not a non-dependant, so the "
        "input does not move them; it does move the members of their family "
        "who pay nothing. Universal Credit does not use this input: a "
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


def rent_shared_with_another_family(benunit, period):
    """Whether a family other than the household head's shares the
    household's rent (liable_for_share_of_household_rent). The head's family
    is always liable, so the flag on the head's own family means nothing."""
    person = benunit.members
    in_sharer_family = person.benunit(
        "liable_for_share_of_household_rent", period
    ) & ~person.benunit("benunit_contains_household_head", period)
    return benunit.any(person.household.any(in_sharer_family))


def _joint_occupiers_by_residence(benunit, period):
    """Pairs of (residence value, whether each family is one of the joint
    occupiers a non-dependant with that value normally resides with)."""
    values = NonDependantResidence
    head_family = benunit("benunit_contains_household_head", period)
    sharer = benunit("liable_for_share_of_household_rent", period) & ~head_family
    rent_is_shared = rent_shared_with_another_family(benunit, period)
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
    non_dependant_normally_resides_with. Members of the joint occupiers'
    families are never counted."""
    person = benunit.members
    residence = person.benunit("non_dependant_normally_resides_with", period)
    source = non_dependant * outside_joint_occupiers(benunit, period)
    count = 0
    for value, joint_occupier in _joint_occupiers_by_residence(benunit, period):
        in_household = benunit.max(person.household.sum(source * (residence == value)))
        count = count + joint_occupier * in_household
    return count


def resides_with_every_joint_occupier(benunit, period):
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
    rent_is_shared = rent_shared_with_another_family(benunit, period)
    return (
        ~outside_joint_occupiers(benunit, period)
        | (residence == NonDependantResidence.EVERY_JOINT_OCCUPIER)
        | ~benunit.project(rent_is_shared)
    )


def housing_benefit_deduction_share(benunit, deductions, highest_share):
    """Each family's share of each of the household's ``deductions`` (one
    amount per person), rounded to the nearest penny a week, half up, and
    then added up (HB reg 74(5)). ``highest_share`` is the most that the
    32-bit shares allow, so as not to round an exact half penny down. A
    family that bears a whole deduction has nothing apportioned, so its
    amount is not rounded."""
    household = benunit.members.household
    position = household.members_position
    total = benunit.empty_array()
    for place in np.unique(position[deductions != 0]):
        deduction = benunit.max(
            household.sum(where(position == place, deductions, 0)),
        )
        pence = np.floor(_weekly_pence(deduction) * highest_share + 0.5)
        total = total + where(
            highest_share >= 1, deduction, pence * WEEKS_IN_YEAR / 100
        )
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


def apportioned_non_dependant_deductions(benunit, period, deductions, equally):
    """For each family, its part of the deductions for the household's
    non-dependants who normally reside with only some of the joint occupiers
    (``deductions``, one amount per person and zero for anyone who is not a
    non-dependant; amounts on people for whom
    resides_with_every_joint_occupier holds are left out, as the callers
    apportion those themselves), each split between the joint occupiers the
    non-dependant normally resides with.

    With ``equally`` false (Housing Benefit, reg 74(5)), each joint
    occupier's part is its share of the rent over the shares of all of them,
    or its people liable for the rent over theirs where those shares sum to
    zero. With ``equally`` true (Council Tax Reduction, SI 2012/2885 Sch 1
    para 8(5)), each part is one over the number of people liable for the
    council tax among them, counted as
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
    residence = person.benunit("non_dependant_normally_resides_with", period)
    source = deductions * ~resides_with_every_joint_occupier(benunit, period)
    if equally:
        # The people council_tax_reduction_joint_liability_share divides by:
        # those liable for the council tax, less students excluded from the
        # scheme (SI 2012/2885 Sch 1 para 7(5)), the applicant always counted.
        liable = person("council_tax_reduction_liable_person", period)
        counted = liable & ~person("in_HE", period)
        applicant_is_student = benunit.sum(counted) == 0
    else:
        liable = person("is_liable_for_household_rent", period)
    liable_in_family = benunit.sum(liable)
    share = benunit("share_of_household_rent", period)
    values = NonDependantResidence
    total = 0
    for value, joint_occupier in _joint_occupiers_by_residence(benunit, period):
        if value == values.EVERY_JOINT_OCCUPIER:
            continue
        liable_in_joint_occupiers = benunit.max(
            person.household.sum(liable & benunit.project(joint_occupier))
        )
        pool = source * (residence == value)
        if equally:
            counted_in_joint_occupiers = benunit.max(
                person.household.sum(counted & benunit.project(joint_occupier))
            )
            part = where(
                (liable_in_family > 0) & (liable_in_joint_occupiers > liable_in_family),
                1 / max_(counted_in_joint_occupiers + applicant_is_student, 1),
                1,
            )
            total = total + joint_occupier * part * benunit.max(
                person.household.sum(pool)
            )
        else:
            share_of_joint_occupiers = _household_total_over_families(
                benunit, period, share, joint_occupier
            )
            weight = where(share_of_joint_occupiers > 0, share, liable_in_family)
            others = _household_total_over_families(
                benunit, period, lower_bound(weight), joint_occupier
            ) - joint_occupier * lower_bound(weight)
            borne = (share_of_joint_occupiers > 0) | (liable_in_joint_occupiers > 0)
            # The most the family's part can be: its highest weight beside
            # the lowest of the others'.
            highest_part = upper_bound(weight) / where(
                borne, upper_bound(weight) + others, 1
            )
            total = total + housing_benefit_deduction_share(
                benunit, pool, joint_occupier * borne * highest_part
            )
    return total
