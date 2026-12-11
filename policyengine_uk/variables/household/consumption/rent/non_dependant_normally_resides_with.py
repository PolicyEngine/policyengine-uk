from policyengine_uk.model_api import *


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
        "Which joint occupiers a family of non-dependants normally resides "
        "with. The choices are the household head's family, all non-head "
        "sharers together, or every joint occupier (the default). Where "
        "there is no sharer, every value means the household head's family. "
        "Housing Benefit also applies this input to non-dependants within a "
        "joint occupier's benefit unit. A non-dependant counts for the "
        "Housing Benefit bedrooms and shared-rate tests of the joint "
        "occupiers they normally reside with. Those occupiers bear the "
        "deduction. National and supported local Council Tax Reduction "
        "deductions use this input for families outside the joint occupiers' "
        "benefit units. A commercial boarder or lodger remains an occupier "
        "for Housing Benefit bedrooms. Universal Credit counts a "
        "non-dependant in one claim (see uc_non_dependants_counted)."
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
    """Whether each person is outside the head's and the sharers' benefit units."""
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
    """Sum the supplied per-person counts or weights for each recipient family."""
    person = benunit.members
    residence = person.benunit("non_dependant_normally_resides_with", period)
    count = 0
    for value, joint_occupier in _joint_occupiers_by_residence(benunit, period):
        in_household = benunit.max(
            person.household.sum(non_dependant * (residence == value))
        )
        count = count + joint_occupier * in_household
    return count


def resides_with_every_joint_occupier(benunit, period, *, include_in_unit=False):
    """Whether the whole rent-sharing group receives this person's deduction.

    Council Tax Reduction keeps the existing shared allocation for an in-unit
    non-dependant. Housing Benefit follows their recorded residence too.
    """
    person = benunit.members
    residence = person.benunit("non_dependant_normally_resides_with", period)
    rent_is_shared = rent_shared_with_another_family(benunit, period)
    every = (
        residence == NonDependantResidence.EVERY_JOINT_OCCUPIER
    ) | ~benunit.project(rent_is_shared)
    if not include_in_unit:
        every |= ~outside_joint_occupiers(benunit, period)
    return every


def apportioned_non_dependant_deductions(benunit, period, deductions, equally):
    """For each family, its part of the deductions for the household's
    non-dependants who normally reside with only some of the joint occupiers
    (one amount per person, zero for anyone without a restricted deduction),
    each split between the joint occupiers the non-dependant normally
    resides with.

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
        if equally:
            counted_in_joint_occupiers = benunit.max(
                person.household.sum(counted & benunit.project(joint_occupier))
            )
            part = where(
                (liable_in_family > 0) & (liable_in_joint_occupiers > liable_in_family),
                1 / max_(counted_in_joint_occupiers + applicant_is_student, 1),
                1,
            )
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
        pool = benunit.max(person.household.sum(deductions * (residence == value)))
        total = total + joint_occupier * part * pool
    return total
