"""Who the claimants of a Universal Credit award are.

A claim is made by a single person or jointly by the two members of a couple
(Welfare Reform Act 2012 s. 2(1)). The work-related groups of ss. 19 to 22 and
the minimum income floor of the Universal Credit Regulations 2013 reg. 62
apply to claimants.
"""

import numpy as np

from policyengine_uk.utils.supplied_inputs import (
    supplied_input,
    supplied_input_periods,
)


def claimants(person, period):
    """The single claimant or the joint claimants.

    The members of the couple are `is_uc_assessed_claimant`: at most two
    people in a benefit unit. A partner who cannot be a joint claimant (reg.
    3(3)) is a member of the couple but not a claimant: no work-related group
    or floor applies to them.
    """
    return person("is_uc_assessed_claimant", period) & ~person(
        "uc_is_ineligible_partner", period
    )


def other_member_of_single_claim(person, period):
    """The partner of a member of a couple who claims as a single person.

    Under reg. 3(3) the member who can claim does so as a single person. The
    other member is still in the couple, so their capital and income count
    (regs. 18(2) and 22(3)), but they are not a claimant for the rules that
    read "a claimant". A flag on a person with no claimant beside them (a
    single person, or a couple neither of whom can claim) marks no such claim.
    """
    return person("uc_is_ineligible_partner", period) & person.benunit(
        "uc_member_of_couple_claims_as_single_person", period
    )


def has_claimant_with_lcwra(benunit, period):
    """Whether a claimant has limited capability for work and work-related
    activity. Reg. 27(1) counts only claimants, and reg. 27(4)(a) gives joint
    claimants one element."""
    person = benunit.members
    claimant = person(
        "is_uc_assessed_claimant", period
    ) & ~other_member_of_single_claim(person, period)
    return benunit.any(claimant & person("uc_limited_capability_for_WRA", period))


def true_this_year_or_before(person, name, period):
    """Whether ``name``, a fact that ends, was entered as true for this year or an
    earlier one: for what stays true after the fact itself has ended."""
    result = person(name, period).astype(bool)
    for source in supplied_input_periods(person, name):
        if source.start.year < period.start.year:
            result = result | supplied_input(person, name, source).astype(bool)
    return result


def latest_year_true(person, name, period):
    """The latest year up to this one for which ``name`` was entered as true, or 0."""
    result = np.where(person(name, period), period.start.year, 0)
    for source in supplied_input_periods(person, name):
        if source.start.year < period.start.year:
            entered = supplied_input(person, name, source).astype(bool)
            result = np.maximum(result, np.where(entered, source.start.year, 0))
    return result


def nomination_year(person, period):
    """Latest year identifying a nominee, or zero if the choice is open.

    The model infers nomination from first-year adoption or responsibility
    for a foster child under one. It stands until changed (reg. 86(4)).
    An only foster parent needs no nomination (reg. 85), so a couple who
    nominated the other parent has to enter `uc_is_responsible_carer`.
    The combined foster or kinship care flag leaves the choice open.
    """
    return np.maximum(
        latest_year_true(person, "uc_is_adopter_in_first_year", period),
        latest_year_true(
            person, "uc_is_responsible_foster_parent_of_child_under_one", period
        ),
    )


def may_be_carer_after_pregnancy(person, period, parameters, nominated_in=None):
    """A member of a couple with a child whose pregnancy was entered for an earlier
    year, while nothing says who the responsible carer is now.

    The exemption for the pregnancy (reg. 89(1)(c)) has ended. But if the couple
    nominated her, she has no floor, or a lower one, as the carer of the child
    (Welfare Reform Act 2012 ss. 19 to 21, regs. 62 and 88). She stays exempt
    until an entry identifies the nominee or the pregnancy question has an
    answer for this year, including one supplied by a reform.
    """
    nobody = np.zeros(person.count, dtype=bool)
    pregnancy = "uc_is_in_pregnancy_or_post_confinement_period"
    variable = person.simulation.tax_benefit_system.get_variable(pregnancy)
    if variable.get_formula(period) is not None:
        return nobody
    year = period.start.year
    entered = [
        source
        for source in supplied_input_periods(person, pregnancy)
        if source.start.year <= year
    ]
    if not entered or entered[-1].start.year == year:
        return nobody
    if supplied_input(person, "uc_is_responsible_carer", period) is not None:
        return nobody
    # A nomination changes nothing once the youngest child has reached this age.
    limit = parameters(
        period
    ).gov.dwp.universal_credit.work_requirements.responsible_carer
    child = person.benunit("uc_youngest_child_age", period)
    claimant = claimants(person, period)
    if nominated_in is None:
        nominated_in = nomination_year(person, period)
    # Reg. 86(2): only one joint claimant can be nominated.
    settled = person.benunit.any(claimant & (nominated_in > 0))
    return (
        supplied_input(person, pregnancy, entered[-1]).astype(bool)
        & ~settled
        & claimant
        & (person.benunit.sum(claimant) == 2)
        & (child < limit.expected_hours.child_age_limit)
    )
