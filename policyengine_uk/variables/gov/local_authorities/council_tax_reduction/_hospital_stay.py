"""Shared parts of the severe disability premium's hospital rules.

The Council Tax Reduction schemes treat a couple's hospital patient as still
paid the disability benefit that the stay stopped, and the patient's carer as
still paid the carer benefit. Each scheme has its own list of benefits. The
shared premium uses one list for the whole of Great Britain.
"""

from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.utils.hospital_carers import match_hospital_carers, resident_carers


def receives_only(person, period, parameters, benefits):
    """Whether ``benefits`` hold every severe disability premium qualifying
    benefit that this person receives, and they receive one."""
    qualifying = parameters(period).gov.dwp.disability_premia.severe_qualifying_benefits
    # The year's list leaves out a benefit that hadn't started.
    named = [benefit for benefit in qualifying if benefit in benefits]
    if not named:
        return person("is_blind", period) & False
    others = [benefit for benefit in qualifying if benefit not in benefits]
    return (add(person, period, named) > 0) & (add(person, period, others) == 0)


def stopped_benefit_counts(
    person,
    period,
    *,
    adult_payment_counts,
    pension_age_payment_counts,
    scottish_adult_dla_counts,
):
    """Whether the disability benefit that a stay stopped is one that the scheme
    lists.

    would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay covers
    four benefits. Every scheme lists Personal Independence Payment, and the
    arguments say where it lists the others. A benefit that isn't stated
    (disability_benefit_stopped_by_hospital_stay) is taken to be one that it
    lists.
    """
    stated = person("disability_benefit_stopped_by_hospital_stay", period)
    benefits = stated.possible_values
    return select(
        [
            stated == benefits.ADULT_DISABILITY_PAYMENT,
            stated == benefits.PENSION_AGE_DISABILITY_PAYMENT,
            stated == benefits.SCOTTISH_ADULT_DISABILITY_LIVING_ALLOWANCE,
        ],
        [adult_payment_counts, pension_age_payment_counts, scottish_adult_dla_counts],
        default=True,
    )


def stated_carer_benefit_counts(
    person, period, *, support_payment_counts, carer_element_counts
):
    """Whether the carer benefit stated for this person
    (carer_benefit_for_caring_for_this_person) is one that the scheme lists. True
    where none is stated."""
    stated = person("carer_benefit_for_caring_for_this_person", period)
    benefits = stated.possible_values
    return select(
        [
            stated == benefits.CARER_SUPPORT_PAYMENT,
            stated == benefits.UNIVERSAL_CREDIT_CARER_ELEMENT,
        ],
        [support_payment_counts, carer_element_counts],
        default=True,
    )


def has_listed_carer(
    person,
    period,
    *,
    award_stopped,
    support_payment_counts,
    carer_element_counts,
):
    """Whether this person has a carer, as is_cared_for_by_carer_benefit_recipient
    says, who isn't on a benefit that the scheme leaves out.

    ``support_payment_counts`` and ``carer_element_counts`` say where the scheme
    lists Carer Support Payment and Universal Credit's carer element. All the
    schemes list Carer's Allowance.

    Where a carer's award stopped in hospital, the carers at home are matched
    again without that patient, so the other partner can get one. Otherwise this
    only takes carers out of the count. That variable doesn't say which benefit
    the carer gets.
    carer_benefit_for_caring_for_this_person can say it. Otherwise the carer
    doesn't count if a carer at home who could be theirs gets only a benefit that
    the scheme leaves out, so that a couple don't lose the premium on a guess.

    ``award_stopped`` says whose carer's award stopped in hospital. The scheme
    counts that award, so a carer at home cares for somebody else.

    Return definite and possible listed matches, the number of listed carers
    at home and the match before checking which benefits the scheme lists.
    """
    variable = "is_cared_for_by_carer_benefit_recipient"
    cared_for = person(variable, period)
    receives = person("receives_carer_benefit", period)
    carer_element = person("has_uc_award_with_carer_element", period)
    listed = (
        person("receives_carers_allowance", period)
        | (person("receives_carer_support_payment", period) & support_payment_counts)
        | (carer_element & carer_element_counts)
    )
    unlisted = (receives | carer_element) & ~listed
    others_unlisted = person.household.sum(unlisted) - unlisted
    others_listed = person.household.sum(listed) - listed
    listed_at_home = person.household.sum(listed)
    matched = cared_for
    if not is_supplied_input(person, variable, period, cared_for):
        # The variable's formula worked out who is cared for, by a carer at home. It
        # leaves out the carer element of someone whose partner is paid for the same
        # person, and gives people a carer from their own family before one from
        # another family. A stated benefit counts only if such a carer gets one that
        # the scheme lists.
        carer = resident_carers(person, period)

        def others(kind):
            kind = carer & kind
            return where(
                person.benunit.sum(carer) - carer > 0,
                person.benunit.sum(kind) - kind,
                person.household.sum(kind) - kind,
            )

        matched = match_hospital_carers(person, period, award_stopped, carer, cared_for)
        others_unlisted = others(unlisted)
        others_listed = others(listed)
        # A stated carer whom nobody else at home can be lives elsewhere.
        outside = others(carer) == 0
        cared_for = matched & ((others_listed > 0) | outside)
    stated = person("carer_benefit_for_caring_for_this_person", period)
    result = cared_for & where(
        stated == stated.possible_values.NOT_STATED,
        others_unlisted == 0,
        stated_carer_benefit_counts(
            person,
            period,
            support_payment_counts=support_payment_counts,
            carer_element_counts=carer_element_counts,
        ),
    )
    possible = result | (
        cared_for & (stated == stated.possible_values.NOT_STATED) & (others_listed > 0)
    )
    return result, possible, listed_at_home, matched
