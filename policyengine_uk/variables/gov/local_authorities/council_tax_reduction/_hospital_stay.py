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


def has_paid_carer(
    person, period, *, award_stopped, support_payment_counts, carer_element_counts
):
    """Whether someone is paid, for caring for this person, a carer benefit that
    the scheme lists.

    ``support_payment_counts`` and ``carer_element_counts`` say where the scheme
    lists Carer Support Payment and Universal Credit's carer element. All the
    schemes list Carer's Allowance.

    A supplied is_cared_for_by_carer_benefit_recipient says who is cared for, but
    not which benefit the carer gets. carer_benefit_for_caring_for_this_person can
    say it. Otherwise someone named doesn't count where the carers in the
    household show that theirs gets only a benefit that the scheme doesn't list. A
    carer who isn't in the household counts.

    With nobody supplied, the model attributes each carer in the household who
    gets a listed benefit. Only one person can be paid for caring for the same
    disabled person (SSCBA 1992 s.70(7ZA) and (7A)), so a paid carer doesn't care
    for a patient whose own carer's award stopped because of the stay
    (``award_stopped``).
    """
    receives = person("receives_carer_benefit", period)
    support_payment_only = person("receives_carer_support_payment", period) & ~person(
        "receives_carers_allowance", period
    )
    carer_element = person("has_uc_award_with_carer_element", period)
    listed_receives = receives & (support_payment_counts | ~support_payment_only)
    listed_element = carer_element & carer_element_counts
    stated_counts = stated_carer_benefit_counts(
        person,
        period,
        support_payment_counts=support_payment_counts,
        carer_element_counts=carer_element_counts,
    )

    stated = person("carer_benefit_for_caring_for_this_person", period)
    benefits = stated.possible_values

    variable = "is_cared_for_by_carer_benefit_recipient"
    attributed = person(variable, period)
    if not is_supplied_input(person, variable, period, attributed):
        # Someone whose stated benefit isn't listed takes no other carer: only one
        # person can be paid for caring for them. Before a scheme lists the carer
        # element, someone stated to have a carer on it keeps the place they have in
        # later years, and that carer doesn't count. So the date only stops the
        # element from counting, and moves no other carer to another family.
        on_element = stated == benefits.UNIVERSAL_CREDIT_CARER_ELEMENT
        return (
            attribute_carers(
                person,
                period,
                receives=listed_receives,
                has_carer_element=listed_element,
                could_be_cared_for=person(
                    "is_severely_disabled_for_carers_allowance", period
                )
                & ~award_stopped
                & (stated_counts | on_element),
            )
            & stated_counts
        )

    # Keep one award per carer, in the input's documented order. As in
    # attribute_carers, a partner's UC element for the same person adds no carer.
    same_person = person.benunit(
        "partners_care_for_same_severely_disabled_person", period
    )
    partner_receives = person.benunit.any(
        person("is_claimant_or_partner", period) & receives
    )
    # Before the scheme lists the element, it can add no listed carer. Leaving it
    # out would only hide who cares for whom.
    element = carer_element & ~(
        carer_element_counts & same_person & partner_receives & ~receives
    )
    awards = np.select(
        [receives & ~support_payment_only, element],
        [
            benefits.CARERS_ALLOWANCE.index,
            benefits.UNIVERSAL_CREDIT_CARER_ELEMENT.index,
        ],
        default=benefits.CARER_SUPPORT_PAYMENT.index,
    )
    listed = listed_receives | (element & carer_element_counts)
    result = attributed & stated_counts
    # Only an unlisted award can override the default for an unspecified
    # carer outside the home. Include stated unlisted awards in the matching.
    carers = receives | element
    targets = attributed & ~award_stopped
    # Where several assignments are equally full, facts decide between them: a
    # couple who claim the reduction, another couple, then the eldest. People of
    # the same age are told apart by what they receive and what is stated for
    # them, then by who heads the household, and only then by their identifier.
    couple = person("is_claimant_or_partner", period) & person.benunit(
        "is_couple", period
    )
    claims = couple & person.benunit("council_tax_reduction_claimant_benunit", period)
    age = person("age", period)
    head = person("is_resolved_household_head", period)
    household = person.household.reference_entity.members_entity_id
    homes = {}
    for i in np.flatnonzero(
        (targets | carers) & person.household.any(carers & ~listed)
    ):
        homes.setdefault(household[i], []).append(i)
    for members in homes.values():
        wanted = {
            i: None if stated[i] == benefits.NOT_STATED.index else stated[i]
            for i in members
            if targets[i]
        }
        paid = {i: awards[i] for i in members if carers[i]}
        order = {
            i: (
                not claims[i],
                not couple[i],
                -age[i],
                targets[i],
                int(stated[i]),
                int(awards[i]) if carers[i] else -1,
                not head[i],
                str(person.ids[i]),
            )
            for i in members
        }
        couple_claiming = [i for i in members if claims[i]]
        matches = _match_carers(wanted, paid, listed, order, couple_claiming)
        for i, carer in matches.items():
            if wanted[i] is None:
                result[i] = listed[carer]
    return result


def _match_carers(wanted, paid, listed, order, couple=()):
    """Match named people to distinct carers in one home.

    Match stated types first. Each successful search adds one person without
    dropping any earlier match, moving carers along an augmenting path if
    needed. This maximises stated matches, then total matches. Try listed
    awards first for unspecified care, and take people in ``order``.

    Nothing says which of two equally full matches is right. So where one of the
    ``couple`` has a listed carer and could have an unlisted one instead, with
    everybody else still matched and as many listed carers used, they have that
    one: a couple don't lose the premium on a guess.
    """
    carers = sorted(paid, key=lambda i: (not listed[i], order[i]))
    assigned = {}

    def place(target, seen):
        for carer in carers:
            if carer == target or carer in seen:
                continue
            if wanted[target] not in (None, paid[carer]):
                continue
            seen.add(carer)
            if carer not in assigned or place(assigned[carer], seen):
                assigned[carer] = target
                return True
        return False

    for target in sorted(wanted, key=lambda i: (wanted[i] is None, order[i])):
        place(target, set())

    for target in couple:
        carer = next((i for i in assigned if assigned[i] == target), None)
        if carer is None or wanted[target] is not None or not listed[carer]:
            continue
        del assigned[carer]
        spare = [i for i in carers if i not in assigned and not listed[i]]
        for other in [i for i in assigned if not listed[i]]:
            theirs = [i for i in [other, *spare] if i != target]
            if theirs and place(assigned[other], {*spare, other}):
                del assigned[other]
                assigned[theirs[0]] = target
                break
        else:
            assigned[carer] = target
    return {target: carer for carer, target in assigned.items()}
