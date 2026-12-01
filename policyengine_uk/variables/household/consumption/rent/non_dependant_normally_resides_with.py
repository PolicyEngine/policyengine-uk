from policyengine_uk.model_api import *
from policyengine_uk.utils.lha import round_half_up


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
        "Which joint occupiers a family's non-dependants normally reside "
        "with for Housing Benefit and Council Tax Reduction. The deduction "
        "formulas use this input for non-dependants in any benefit unit, "
        "including a joint occupier's. This is a question of fact. A "
        "non-dependant who lives with all of them, such as a friend "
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
    rent. The size criteria count a joint occupier's in-unit adult
    non-dependant on that joint occupier's claim."""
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


def non_dependants_residing_with(
    benunit, period, non_dependant, *, single_household=None
):
    """For each family, the sum of ``non_dependant`` (a count or weight for
    each member of a non-dependant family, zero for anyone else) over the
    household's people who normally reside with it under
    non_dependant_normally_resides_with. Members of the joint occupiers'
    families are excluded. With single_household, each marked family counts
    the people who normally reside with any of the marked families.
    """
    person = benunit.members
    residence = person.benunit("non_dependant_normally_resides_with", period)
    source = non_dependant * outside_joint_occupiers(benunit, period)
    count = 0
    for value, joint_occupier in _joint_occupiers_by_residence(benunit, period):
        in_household = benunit.max(person.household.sum(source * (residence == value)))
        if single_household is not None:
            resides_with_group = benunit.any(
                person.household.any(benunit.project(joint_occupier & single_household))
            )
            joint_occupier = where(single_household, resides_with_group, joint_occupier)
        count = count + joint_occupier * in_household
    return count


def resides_with_every_joint_occupier(benunit, period):
    """Whether each person's family specifies the default residence with all
    joint occupiers. With no other joint occupier, every value refers to the
    household head's family and preserves supplied apportionment shares."""
    person = benunit.members
    residence = person.benunit("non_dependant_normally_resides_with", period)
    rent_is_shared = rent_shared_with_another_family(benunit, period)
    return (residence == NonDependantResidence.EVERY_JOINT_OCCUPIER) | ~benunit.project(
        rent_is_shared
    )


def _apportion_housing_benefit_deductions(benunit, source, part):
    """Round each split deduction to weekly pennies under reg 74(5)."""
    person = benunit.members
    positions = person.simulation.populations["household"].members_position
    total = 0
    for position in np.unique(positions[source != 0]):
        annual_amount = benunit.max(
            person.household.sum(source * (positions == position))
        )
        weekly_amount = annual_amount / WEEKS_IN_YEAR
        weekly_pennies = round_half_up(weekly_amount)
        # Recover exact weekly rates from annual amounts stored as float32.
        weekly_amount = where(
            np.isclose(
                weekly_amount, weekly_pennies, rtol=np.finfo(np.float32).eps, atol=0
            ),
            weekly_pennies,
            weekly_amount,
        )
        rounded_share = round_half_up(weekly_amount * part) * WEEKS_IN_YEAR
        total = total + where(
            (part > 0) & (part < 1), rounded_share, part * annual_amount
        )
    return total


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
    zero. The council rounds each apportioned weekly deduction to the nearest
    penny. With ``equally`` true (Council Tax Reduction, SI 2012/2885 Sch 1
    para 8(5)), each part is one over the number of legally liable people
    among the hosts, including a student who is liable for the council tax.
    A family that is a non-dependant's only host, a couple included, bears
    the whole deduction (HB Guidance Manual A5 para 5.622). The model cannot tell
    whether both partners are named tenants liable under LGFA 1992 s.6 (when
    the literal para 8(5) would split it between them) or liable only as
    spouses (s.9).
    """
    person = benunit.members
    residence = person.benunit("non_dependant_normally_resides_with", period)
    source = deductions * ~resides_with_every_joint_occupier(benunit, period)
    if equally:
        # Paragraph 8(5) apportions by legal liability. Paragraph 7(5)
        # excludes students when calculating the maximum reduction.
        liable = person("council_tax_reduction_liable_person", period)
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
        by_residence = source * (residence == value)
        if equally:
            part = where(
                (liable_in_family > 0) & (liable_in_joint_occupiers > liable_in_family),
                1 / max_(liable_in_joint_occupiers, 1),
                1,
            )
            apportioned = part * benunit.max(person.household.sum(by_residence))
        else:
            share_of_joint_occupiers = _household_total_over_families(
                benunit, period, share, joint_occupier
            )
            part = where(
                share_of_joint_occupiers > 0,
                share
                / where(share_of_joint_occupiers > 0, share_of_joint_occupiers, 1),
                liable_in_family / max_(liable_in_joint_occupiers, 1),
            )
            apportioned = _apportion_housing_benefit_deductions(
                benunit, by_residence, part
            )
        total = total + joint_occupier * apportioned
    return total
