"""Shared parts of the severe disability premium's hospital rules.

The Council Tax Reduction schemes treat a couple's hospital patient as still
paid the disability benefit that the stay stopped, and the patient's carer as
still paid the carer benefit. Each scheme has its own list of benefits. The
shared premium uses one list for the whole of Great Britain.
"""

from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input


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


def _certain_patients(choices):
    """Keep patients with listed care in every equally preferred assignment.

    Each row is one carer's possible placements. For each set of occupied
    places keep only the best score and intersect listed patients on ties.
    A carer may instead care outside the home. Scheme lists never affect
    which placements win.
    """
    states = {frozenset(): ((0, 0, ()), frozenset())}
    for row in choices:
        updated = states.copy()
        for taken, ((partners, others, ages), counted) in states.items():
            for target, own, partner, age, listed in row:
                if target in taken:
                    continue
                patients = taken | {target}
                score = (
                    partners + int(own and partner),
                    others + int(own and not partner),
                    ages if own else tuple(sorted((*ages, age), reverse=True)),
                )
                covered = counted | {target} if listed else counted
                if patients in updated:
                    best, certain = updated[patients]
                    if best > score:
                        continue
                    if best == score:
                        covered = covered & certain
                updated[patients] = score, covered
        states = updated
    best = max(score for score, _ in states.values())
    return frozenset.intersection(
        *(covered for score, covered in states.values() if score == best)
    )


def _resident_care(
    person, period, stopped, listed, stated_counts, allowance, support, element
):
    """Match within families first, then to older families' claimants or partners."""
    partner = person("is_claimant_or_partner", period)
    eligible = person("is_severely_disabled_for_carers_allowance", period) & ~stopped
    same = partner & person.benunit(
        "partners_care_for_same_severely_disabled_person", period
    )
    receives = person("receives_carer_benefit", period)
    # A partner's element adds no entitlement for the same person
    # (SSCBA 1992 s.70(7ZA)). Resolve this before applying any scheme list.
    carer = receives | (element & ~(same & person.benunit.any(partner & receives)))
    stated = person("carer_benefit_for_caring_for_this_person", period).decode_to_str()
    awards = {
        "CARERS_ALLOWANCE": allowance,
        "CARER_SUPPORT_PAYMENT": support,
        "UNIVERSAL_CREDIT_CARER_ELEMENT": element,
        "NOT_STATED": carer,
    }
    eldest = person.benunit.max(person("age", period))
    units = person.simulation.populations["benunit"].members_entity_id
    homes = person.simulation.populations["household"].members_entity_id
    result = np.zeros_like(carer)
    groups = {}
    for i in np.flatnonzero((eligible | carer) & person.household.any(carer)):
        groups.setdefault(homes[i], []).append(i)
    for members in groups.values():
        choices = {}
        for i in members:
            if not carer[i]:
                continue
            key = ("shared", units[i]) if same[i] else ("person", i)
            row = choices.setdefault(key, [])
            for j in members:
                own = units[i] == units[j]
                if i == j or not eligible[j] or not (own or partner[j]):
                    continue
                if same[i] and own and partner[j] and (receives[j] or element[j]):
                    continue
                if awards[stated[j]][i]:
                    row.append(
                        (j, own, partner[j], eldest[j], listed[i] and stated_counts[j])
                    )
        for j in _certain_patients(choices.values()):
            result[j] = True
    return result


def listed_carers(
    person, period, stopped, *, support_payment_counts, carer_element_counts
):
    """Return definite and possible listed care and the number of listed carers.

    Explicit care can come from outside the home. Only infer placements when
    the caller has left the care relationship to the model.
    """
    variable = "is_cared_for_by_carer_benefit_recipient"
    cared_for = person(variable, period)
    receives = person("receives_carer_benefit", period)
    carer_element = person("has_uc_award_with_carer_element", period)
    allowance = person("receives_carers_allowance", period)
    support = person("receives_carer_support_payment", period)
    listed = (
        allowance
        | (support & support_payment_counts)
        | (carer_element & carer_element_counts)
    )
    stated_counts = stated_carer_benefit_counts(
        person,
        period,
        support_payment_counts=support_payment_counts,
        carer_element_counts=carer_element_counts,
    )
    if not is_supplied_input(person, variable, period, cared_for):
        certain = _resident_care(
            person,
            period,
            stopped,
            listed,
            stated_counts,
            allowance,
            support,
            carer_element,
        )
        return certain, certain, person.household.sum(listed)
    unlisted = (receives | carer_element) & ~listed
    others_unlisted = person.household.sum(unlisted) - unlisted
    others_listed = person.household.sum(listed) - listed
    listed_at_home = person.household.sum(listed)
    stated = person("carer_benefit_for_caring_for_this_person", period)
    unspecified = stated == stated.possible_values.NOT_STATED
    result = cared_for & where(
        unspecified,
        others_unlisted == 0,
        stated_counts,
    )
    possible = result | (cared_for & unspecified & (others_listed > 0))
    return result, possible, listed_at_home
