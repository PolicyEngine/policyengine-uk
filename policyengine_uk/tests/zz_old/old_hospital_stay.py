"""Shared parts of the severe disability premium's hospital rules.

The Council Tax Reduction schemes treat a couple's hospital patient as still
paid the disability benefit that the stay stopped, and the patient's carer as
still paid the carer benefit. Each scheme has its own list of benefits. The
shared premium uses one list for the whole of Great Britain.
"""

from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.household.demographic.is_cared_for_by_carer_benefit_recipient import (
    attribute_carers,
)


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


def has_paid_carer(
    person, period, *, award_stopped, support_payment_counts, carer_element_counts
):
    """Whether someone is paid a carer benefit for caring for this person.

    A supplied is_cared_for_by_carer_benefit_recipient says who is cared for.
    Otherwise the model attributes each carer in the household. Only one person
    can be paid for caring for the same disabled person (SSCBA 1992 s.70(7ZA) and
    (7A)), so a paid carer doesn't care for a patient whose own carer's award
    stopped because of the stay (``award_stopped``).

    ``support_payment_counts`` and ``carer_element_counts`` say where the scheme
    lists Carer Support Payment and Universal Credit's carer element. All the
    schemes list Carer's Allowance.
    """
    variable = "is_cared_for_by_carer_benefit_recipient"
    attributed = person(variable, period)
    if is_supplied_input(person, variable, period, attributed):
        return attributed
    support_payment_only = person("receives_carer_support_payment", period) & ~person(
        "receives_carers_allowance", period
    )
    return attribute_carers(
        person,
        period,
        receives=person("receives_carer_benefit", period)
        & (support_payment_counts | ~support_payment_only),
        has_carer_element=person("has_uc_award_with_carer_element", period)
        & carer_element_counts,
        could_be_cared_for=person("is_severely_disabled_for_carers_allowance", period)
        & ~award_stopped,
    )
