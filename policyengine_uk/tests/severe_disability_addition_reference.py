"""Independent reference: Pension Credit severe disability additional amount.

Test oracle for test_severe_disability_addition_properties.py. It was written
from the law text and a written specification by a separate agent that did not
see the implementation under test. The later edits are rule 3 (which unit's
claimant or partner a carer in another benefit unit is treated as caring for)
and rule 5 (hospital patients deemed in receipt under para 1(2)(b) to (bd)),
both marked below. Rule 5 too was written from the law text alone, without
seeing the implementation.

State Pension Credit Regulations 2002 (SI 2002/1792):
  * regulation 6(4) and 6(5)                      (law/spc_reg6.txt)
  * Schedule I, Part I, paragraph 1(1)(a)-(c)      (law/spc_sch1_p1.txt)
  * Schedule I, Part I, paragraph 1(2)(b)-(bd)     (legislation.gov.uk, 2026-12-13)
  * Schedule I, Part I, paragraph 2                (law/spc_sch1_p2.txt)
  * Schedule I, Part I, paragraph 3                (law/spc_sch1_p3.txt)

Written from the law text and the differential-test spec only. It does not
import or read the PolicyEngine implementation under test.

``reference_rates(household)`` returns, for every benefit unit, the number of
single-rate severe disability additional amounts: 0, 1 (reg 6(5)(a), £86.05)
or 2 (reg 6(5)(b), £172.10).

Input format::

    household = {
        "benunits": {bu_id: {"claimant_or_partner": [pid, ...],
                             "others": [pid, ...]}},
        "people": {pid: {"age": int,
                         "qualifying_benefit": bool,
                         "blind": bool,
                         "qualifying_young_person": bool,
                         "receives_carer_benefit": bool,
                         # Optional, False when absent (rule 5):
                         "deemed_by_1_2_b": bool,
                         "deemed_by_1_2_ba_to_bd": bool}},
    }

A unit with two ``claimant_or_partner`` entries is a couple; with one, a single
claimant. ``others`` are unit members who are neither claimant nor partner.

``qualifying_benefit`` is actual receipt. ``deemed_by_1_2_b``: the person would
receive attendance allowance or the care component of disability living
allowance at the highest or middle rate but for being a patient for a period
exceeding 28 days (para 1(2)(b)). ``deemed_by_1_2_ba_to_bd``: the person would
receive the daily living component of personal independence payment or adult
disability payment, pension age disability payment, or the care component of
Scottish adult disability living allowance, but for that benefit's hospital
rules (para 1(2)(ba) to (bd)). Both are inputs; the oracle does not test the
28 days or the hospital rules themselves.

Modelling rules (from the spec; each is applied literally below):

1. Qualifying benefit [as amended by rule 5]. A person satisfies para
   1(1)(a)(i) and (c)(i) iff ``qualifying_benefit`` (actual receipt; the
   para 1(2)(a) and (c) deeming rules are not modelled). Para 1(1)(b)(i)
   also counts hospital deeming (rule 5).
2. Residence. Para 1(1)(a)(ii), (b)(ii) and (c)(iii) fail if anyone in the
   household other than this unit's claimant/partner is aged 18 or over and is
   not a para 2 person. Modelled para 2 persons: qualifying benefit in actual
   receipt (2(2)(a); rule 5), blind (2(2)(b)), qualifying young person
   (2(2)(f)). No other exceptions.
3. Carers [as amended]. Nobody cares for themselves, each award is for one
   person, and each person has at most one carer. Within their own unit,
   carers care for qualifying claimants/partners first and then other
   qualifying members (such as a disabled child). Every carer left over cares
   for a qualifying claimant/partner of another unit who is not yet cared
   for; the units take them in turn, eldest member first. This rule is
   implemented as explicit person-to-person matching, independently of the
   implementation's counting.
4. Heads. Para 1(1)(a) applies to singles; (b) and then (c) apply to couples.
   (c) applies only where (b) does not, and (c)(iv) needs no carer for the
   partner to whom (c)(i) applies. If both partners qualify, either may be the
   (c)(i) person, and the other must be blind. Then reg 6(5): 2 if (b) is
   satisfied otherwise than by virtue of para 1(2)(b) (rule 5) and nobody
   cares for either partner; otherwise 1 if any of (a), (b) or (c) is
   satisfied; otherwise 0.
5. Hospital deeming [added]. Para 1(2)(b) to (bd) treat a person as in receipt
   "for the purposes of sub-paragraph (1)(b)" only, so deeming counts for head
   (b)(i) and nowhere else.
   * A partner satisfies (b)(i) if they actually receive a qualifying benefit
     (``qualifying_benefit``) or either flag is set.
   * Heads (a)(i) and (c)(i) and the para 2(2)(a) residence exception ask
     whether a person "is in receipt of" the list, and read actual receipt
     only, as before.
   * Reg 6(5)(b) needs (b) to be satisfied "otherwise than by virtue of
     paragraph 1(2)(b)". That holds when every partner either actually
     receives a qualifying benefit or has ``deemed_by_1_2_ba_to_bd`` set. A
     partner who meets (b)(i) only through ``deemed_by_1_2_b`` withholds the
     double rate, but head (b) still gives one rate under reg 6(5)(a). Reg
     6(5)(b) names 1(2)(b) alone, so deeming under (ba) to (bd) withholds
     nothing.
   * Carers: rule 3 is unchanged, so only ``qualifying_benefit`` makes someone
     a carer's target and a person who is only deemed in receipt never is.
     Carer's Allowance, for one, needs the person cared for to have a
     qualifying benefit payable (SSCBA 1992 s.70(2)), and the hospital rules
     stop it being paid.

Not modelled (outside the spec): reg 6(2)-(3) prisoners and members of
religious orders; para 1(2)(a) (backdated awards, payments in lieu) and 1(2)(c)
(carer benefit before its first payment); whether a person meets para 1(2)(b)
to (bd) (the 28-day patient period, each benefit's hospital rules), which is
an input (rule 5); para 1(3) 28-week run-on for regained sight; para 2(2)(c),
(d), (e), 2(3)-(7); para 3 (what counts as "residing with"). Everyone in
``people`` counts as normally residing with every benefit unit in the
household.
"""

from __future__ import annotations

from itertools import combinations
from typing import Any, Hashable, Mapping, Sequence

Person = Mapping[str, Any]
PersonId = Hashable

# Sch I para 1(1)(a)(ii), (b)(ii), (c)(iii): "no person who has attained the age of 18".
# A person "has attained the age of 18" on their 18th birthday, so the test is age >= 18.
ADULT_AGE = 18


# ---------------------------------------------------------------------------
# Rule 1: the qualifying disability benefit
# ---------------------------------------------------------------------------


def qualifies(person: Person) -> bool:
    """Sch I para 1(1)(a)(i), (b)(i) and (c)(i): receipt of a qualifying benefit.

    Law, para 1(1)(a)(i): "he is in receipt of attendance allowance , pension age
    disability payment , the care component of disability living allowance at the
    highest or middle rate [...] the daily living component of personal
    independence payment at the standard or enhanced rate [...] or armed forces
    independence payment".

    (b)(i) asks that "both partners are in receipt of" the same list and (c)(i)
    that "either the claimant or his partner is in receipt of" it.

    Spec rule 1: a person qualifies iff ``qualifying_benefit``. This is actual
    receipt. It decides (a)(i), (c)(i), the para 2(2)(a) exception and whom a
    carer can care for. Deemed receipt counts only for (b)(i)
    (``meets_head_b_i``, rule 5).
    """
    return bool(person["qualifying_benefit"])


# ---------------------------------------------------------------------------
# Rule 2: the residence (non-dependant) condition
# ---------------------------------------------------------------------------


def is_paragraph_2_person(person: Person) -> bool:
    """Sch I para 2: residents whose presence is ignored for the residence test.

    Law, para 2(1): "For the purposes of paragraph 1(1)(a)(ii), (b)(ii) and
    (c)(iii), this paragraph applies to the persons specified in the following
    sub-paragraphs."

    Modelled heads of para 2(2), "A person who--":
      (a) "is in receipt of attendance allowance , pension age disability payment ,
          the care component of disability living allowance at the highest or middle
          rate [...] or armed forces independence payment;"  -> qualifying_benefit
      (b) "is certified as severely sight impaired or blind by a consultant
          ophthalmologist;"                                   -> blind
      (f) "is a person who is a qualifying young person within the meaning of
          regulation 4A or child as defined in section 40 of the 2012 Act."
                                                              -> qualifying_young_person
          (A section 40 "child" is under 16, so the age test already ignores
          them.)

    Spec rule 2: no other exceptions. 2(2)(c)-(e) and 2(3)-(7) are not modelled.
    Rule 5: (a) reads actual receipt; hospital deeming does not apply here.
    """
    return bool(
        person["qualifying_benefit"]  # para 2(2)(a)
        or person["blind"]  # para 2(2)(b)
        or person["qualifying_young_person"]  # para 2(2)(f)
    )


def is_disqualifying_resident(person: Person) -> bool:
    """A resident who breaks the residence condition.

    Law, para 1(1)(a)(ii): "no person who has attained the age of 18 is normally
    residing with the claimant, nor is the claimant normally residing with such a
    person, other than a person to whom paragraph 2 applies".
    """
    return person["age"] >= ADULT_AGE and not is_paragraph_2_person(person)


def residence_condition_met(
    people: Mapping[PersonId, Person],
    claimant_or_partner: Sequence[PersonId],
) -> bool:
    """Sch I para 1(1)(a)(ii) (single), (b)(ii) first limb and (c)(iii) (couple).

    Law, para 1(1)(a)(ii): "no person who has attained the age of 18 is normally
    residing with the claimant, nor is the claimant normally residing with such a
    person, other than a person to whom paragraph 2 applies".

    Law, para 1(1)(b)(ii) and (c)(iii): "no person who has attained the age of 18
    is normally residing with the partners, nor are the partners normally residing
    with such a person, other than a person to whom paragraph 2 applies".

    Spec rule 2: everyone in the household except this unit's claimant/partner is
    tested. That covers "others" in this unit and every member of any other unit.
    A partner is never "residing with the partners" in this sense, so an adult
    partner without a qualifying benefit does not break the condition.
    """
    own = set(claimant_or_partner)
    return not any(
        is_disqualifying_resident(person)
        for pid, person in people.items()
        if pid not in own
    )


# ---------------------------------------------------------------------------
# Rule 3: who is cared for (carer's allowance, carer support payment, UC carer element)
# ---------------------------------------------------------------------------


def _members(unit: Mapping[str, Any]) -> list:
    return list(unit["claimant_or_partner"]) + list(unit.get("others", []))


def _best_within_unit(people, unit):
    """[Rule 3 as amended, within a unit] Match carers to people they care for.

    Each carer cares for at most one person in their own unit who receives a
    qualifying benefit, never themselves; each such person has at most one
    carer. Among all such matchings, take one that cares for the most
    qualifying claimants/partners, and then the most people. Enumerated by
    brute force (units are small). Returns (the number of qualifying
    claimant/partners cared for, the number of carers left unmatched).
    """
    cp = list(unit["claimant_or_partner"])
    members = _members(unit)
    carers = [p for p in members if people[p]["receives_carer_benefit"]]
    targets = [p for p in members if qualifies(people[p])]
    best_key = None

    def search(i, used, pairs):
        nonlocal best_key
        if i == len(carers):
            covered = {t for _, t in pairs}
            key = (len(covered & set(cp)), len(covered))
            if best_key is None or key > best_key:
                best_key = key
            return
        carer = carers[i]
        search(i + 1, used, pairs)  # this carer cares for no one in the unit
        for t in targets:
            if t != carer and t not in used:
                search(i + 1, used | {t}, pairs + [(carer, t)])

    search(0, frozenset(), [])
    cp_count, total = best_key
    return cp_count, len(carers) - total


def _feasible(carer_units, demand):
    """Can each unit receive demand[unit] carers, one person each, from carers
    who are not in that unit? Bipartite matching (augmenting paths)."""
    slots = [u for u, n in demand.items() for _ in range(n)]
    match = {}

    def assign(c, seen):
        for s_i, u in enumerate(slots):
            if s_i in seen or carer_units[c] == u:
                continue
            seen.add(s_i)
            if s_i not in match or assign(match[s_i], seen):
                match[s_i] = c
                return True
        return False

    return sum(assign(c, set()) for c in range(len(carer_units))) == len(slots)


def household_carer_assignments(household: Mapping[str, Any]) -> dict:
    """Every allowed set of cared-for claimant/partners, for each unit.

    The carer conditions are para 1(1)(a)(iii), (b)(ii) second limb, (c)(iv) and
    reg 6(5)(b). Each asks whether a person "is entitled to and in receipt of an
    allowance under section 70 of the 1992 Act (carer's allowance) or carer support
    payment , or has an award of universal credit which includes the carer
    element, in respect of caring for" a named person. SSCBA 1992 s.70(7): "No
    person shall be entitled for the same day to (a) more than one allowance
    under this section", so each award is for one person.

    Rule 3 [as amended; person-to-person matching, not the implementation's
    counting]:
      * Nobody cares for themselves, and each person has at most one carer.
      * Within their own unit, carers care for qualifying claimants/partners
        first and then other qualifying members (such as a disabled child),
        as many as possible (``_best_within_unit``).
      * Every carer left over cares for a qualifying claimant/partner of
        another unit who is not yet cared for. The units, eldest member first
        (ties in person order, the order people are listed in the input),
        each take the most such carers that can still be placed without
        taking any from an earlier unit (``_feasible``).

    Rule 3 does not say which partner a carer takes when both qualify and
    neither is yet cared for. This returns every allowed set, and
    ``reference_rates`` asserts that the answer is the same for all of them.
    """
    people = household["people"]
    units = household["benunits"]
    position = {pid: i for i, pid in enumerate(people)}
    qualifying, cared_within, carer_units = {}, {}, []
    for bu_id, unit in units.items():
        qualifying[bu_id] = [
            p for p in unit["claimant_or_partner"] if qualifies(people[p])
        ]
        cp_count, left_over = _best_within_unit(people, unit)
        cared_within[bu_id] = cp_count
        carer_units += [bu_id] * left_over

    def eldest_key(bu_id):
        members = _members(units[bu_id])
        oldest = max(people[p]["age"] for p in members)
        first = min(position[p] for p in members if people[p]["age"] == oldest)
        return (-oldest, first)

    from_other_units = {}
    for bu_id in sorted(units, key=eldest_key):
        needed = len(qualifying[bu_id]) - cared_within[bu_id]
        for k in range(needed, -1, -1):
            if _feasible(carer_units, {**from_other_units, bu_id: k}):
                from_other_units[bu_id] = k
                break

    result = {}
    for bu_id, unit in units.items():
        cared_count = cared_within[bu_id] + from_other_units[bu_id]
        cp = list(unit["claimant_or_partner"])
        # A claimant/partner caring for a qualifying partner fixes who is cared
        # for; otherwise any of the qualifying claimant/partners may be.
        must = frozenset(
            other
            for p in cp
            if people[p]["receives_carer_benefit"]
            for other in cp
            if other != p and qualifies(people[other])
        )
        if len(must) > cared_count:
            must = frozenset()
        rest = [q for q in qualifying[bu_id] if q not in must]
        result[bu_id] = [
            must | frozenset(choice)
            for choice in combinations(rest, cared_count - len(must))
        ]
    return result


# ---------------------------------------------------------------------------
# Rule 4: the three heads of para 1(1) and reg 6(5)
# ---------------------------------------------------------------------------


def head_a_satisfied(
    people: Mapping[PersonId, Person],
    claimant: PersonId,
    residence_ok: bool,
    cared_for: frozenset,
) -> bool:
    """Sch I para 1(1)(a): "in the case of a claimant who has no partner--"

    (i)   "he is in receipt of attendance allowance , [...] or armed forces
          independence payment; and"
    (ii)  "no person who has attained the age of 18 is normally residing with the
          claimant, [...] other than a person to whom paragraph 2 applies; and"
    (iii) "no person is entitled to and in receipt of an allowance under section 70
          of the 1992 Act (carer's allowance) or carer support payment , or has an
          award of universal credit which includes the carer element, in respect of
          caring for him;"

    Rule 5: (a)(i) reads actual receipt; hospital deeming does not apply here.
    """
    return (
        qualifies(people[claimant])  # (a)(i)
        and residence_ok  # (a)(ii)
        and claimant not in cared_for  # (a)(iii)
    )


def head_b_satisfied(
    people: Mapping[PersonId, Person],
    partners: Sequence[PersonId],
    residence_ok: bool,
    cared_for: frozenset,
) -> bool:
    """Sch I para 1(1)(b): "in the case of a claimant who has a partner--"

      (i)   "both partners are in receipt of attendance allowance , [...] or armed
            forces independence payment; and"
      (ii)  "no person who has attained the age of 18 is normally residing with the
            partners, [...] other than a person to whom paragraph 2 applies; and
            either a person is entitled to, and in receipt of, an allowance under
            section 70 of the 1992 Act or carer support payment , or has an award of
            universal credit which includes the carer element, in respect of caring
            for one only of the partners or, as the case may be, no person is
            entitled to, and in receipt of, such an allowance [...] in respect of
            caring for either partner;"

    (b)(i) counts receipt deemed under para 1(2)(b) to (bd) (rule 5). The
    carer limb of (b)(ii) holds when zero or one partner is cared for. It fails
    only when both are.
    """
    both_qualify = all(meets_head_b_i(people[pid]) for pid in partners)  # (b)(i)
    partners_cared_for = sum(1 for pid in partners if pid in cared_for)
    carer_limb = partners_cared_for <= 1  # (b)(ii): "one only" or "either" (none)
    return both_qualify and residence_ok and carer_limb


def head_c_satisfied(
    people: Mapping[PersonId, Person],
    partners: Sequence[PersonId],
    residence_ok: bool,
    cared_for: frozenset,
) -> bool:
    """Sch I para 1(1)(c): "in the case of a claimant who has a partner and to whom
    head (b) does not apply--"

      (i)   "either the claimant or his partner is in receipt of attendance
            allowance , [...] or armed forces independence payment; and"
      (ii)  "the other partner is certified as severely sight impaired or blind by a
            consultant ophthalmologist; and"
      (iii) "no person who has attained the age of 18 is normally residing with the
            partners, [...] other than a person to whom paragraph 2 applies; and"
      (iv)  "no person is entitled to and in receipt of an allowance under section 70
            of the 1992 Act or carer support payment , or has an award of universal
            credit which includes the carer element, in respect of caring for the
            person to whom head (c) (i) above applies."

    The caller checks "to whom head (b) does not apply". Where both partners
    qualify, either may be the (c)(i) person (spec rule 4), so (c) holds if any
    ordered choice works. Rule 5: (c)(i) reads actual receipt; hospital
    deeming does not apply here.
    """
    first, second = partners
    for c_i_person, other_partner in ((first, second), (second, first)):
        if (
            qualifies(people[c_i_person])  # (c)(i)
            and people[other_partner]["blind"]  # (c)(ii)
            and residence_ok  # (c)(iii)
            and c_i_person not in cared_for  # (c)(iv)
        ):
            return True
    return False


def rates_for_unit(
    people: Mapping[PersonId, Person],
    claimant_or_partner: Sequence[PersonId],
    cared_for: frozenset,
) -> int:
    """Reg 6(4) and 6(5) for one benefit unit and one carer assignment.

    Law, reg 6(4): "Except in a case to which paragraph (3) applies, an amount
    additional to that prescribed in paragraph (1) shall be applicable under
    paragraph (5) if the claimant is treated as being a severely disabled person in
    accordance with paragraph 1 of Part I of Schedule I."

    Law, reg 6(5): "The additional amount applicable is--
      (a) except where paragraph (b) applies, £86.05 per week if paragraph 1(1)(a),
          (b) or (c) of Part I of Schedule I is satisfied; or
      (b) £172.10 per week if paragraph 1(1)(b) of Part I of Schedule I is satisfied
          otherwise than by virtue of paragraph 1(2)(b) of that Part and no one is
          entitled to and in receipt of an allowance under section 70 of the 1992
          Act or carer support payment , or has an award of universal credit which
          includes the carer element under regulation 29 of the Universal Credit
          Regulations 2013, in respect of caring for either partner."

    The 1(2)(b) proviso, "otherwise than by virtue of paragraph 1(2)(b)", holds
    when every partner meets (b)(i) by actual receipt or by para 1(2)(ba) to
    (bd) (rule 5). Where a partner meets (b)(i) only by 1(2)(b), (b) gives one
    rate under 6(5)(a). Reg 6(3) (prisoners, religious orders) is not modelled.
    """
    residence_ok = residence_condition_met(people, claimant_or_partner)

    if len(claimant_or_partner) == 1:
        (claimant,) = claimant_or_partner
        return 1 if head_a_satisfied(people, claimant, residence_ok, cared_for) else 0

    partners = list(claimant_or_partner)
    b = head_b_satisfied(people, partners, residence_ok, cared_for)
    # (c) applies only "to whom head (b) does not apply".
    c = (not b) and head_c_satisfied(people, partners, residence_ok, cared_for)
    nobody_cares_for_either = not any(pid in cared_for for pid in partners)
    # Reg 6(5)(b): "otherwise than by virtue of paragraph 1(2)(b)" (rule 5).
    not_by_1_2_b = all(
        meets_head_b_i_otherwise_than_by_1_2_b(people[pid]) for pid in partners
    )
    if b and not_by_1_2_b and nobody_cares_for_either:
        return 2  # reg 6(5)(b)
    if b or c:
        return 1  # reg 6(5)(a)
    return 0


# ---------------------------------------------------------------------------
# Rule 5: hospital patients deemed in receipt (para 1(2)(b) to (bd))
# ---------------------------------------------------------------------------


def deemed_by_1_2_b(person: Person) -> bool:
    """Para 1(2)(b): a person is treated "for the purposes of sub-paragraph
    (1)(b) as being in receipt of attendance allowance or the care component of
    disability living allowance at the highest or middle rate [...] if he
    would, but for his being a patient for a period exceeding 28 days, be so in
    receipt".

    Optional input; absent means False.
    """
    return bool(person.get("deemed_by_1_2_b", False))


def deemed_by_1_2_ba_to_bd(person: Person) -> bool:
    """Para 1(2)(ba) to (bd): a person is treated, "for the purposes of
    sub-paragraph (1)(b)", as in receipt of the daily living component of
    personal independence payment or adult disability payment, pension age
    disability payment, or the care component of Scottish adult disability
    living allowance, if they would be so in receipt but for that benefit's
    hospital rules (the regulations that heads (ba) to (bd) each name).

    Optional input; absent means False.
    """
    return bool(person.get("deemed_by_1_2_ba_to_bd", False))


def meets_head_b_i(person: Person) -> bool:
    """Para 1(1)(b)(i) for one partner: actual or deemed receipt.

    Rule 5: para 1(2)(b) to (bd) deem receipt "for the purposes of
    sub-paragraph (1)(b)", so either flag counts here and nowhere else.
    """
    return (
        qualifies(person) or deemed_by_1_2_b(person) or deemed_by_1_2_ba_to_bd(person)
    )


def meets_head_b_i_otherwise_than_by_1_2_b(person: Person) -> bool:
    """Reg 6(5)(b), for one partner: meets (b)(i) "otherwise than by virtue of
    paragraph 1(2)(b)".

    Rule 5: by actual receipt or by para 1(2)(ba) to (bd), which reg 6(5)(b)
    does not name. A partner with the 1(2)(b) flag who also actually receives
    a qualifying benefit passes.
    """
    return qualifies(person) or deemed_by_1_2_ba_to_bd(person)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


_PERSON_FIELDS = (
    "age",
    "qualifying_benefit",
    "blind",
    "qualifying_young_person",
    "receives_carer_benefit",
)


def _validate(household: Mapping[str, Any]) -> None:
    people = household["people"]
    seen: dict = {}
    for bu_id, unit in household["benunits"].items():
        cp = list(unit["claimant_or_partner"])
        if len(cp) not in (1, 2):
            raise ValueError(
                f"benefit unit {bu_id!r} needs 1 or 2 claimant_or_partner, got {len(cp)}"
            )
        for pid in cp + list(unit.get("others", [])):
            if pid not in people:
                raise ValueError(f"benefit unit {bu_id!r} names unknown person {pid!r}")
            if pid in seen:
                raise ValueError(
                    f"person {pid!r} appears in benefit units {seen[pid]!r} and {bu_id!r}"
                )
            seen[pid] = bu_id
    for pid, person in people.items():
        missing = [f for f in _PERSON_FIELDS if f not in person]
        if missing:
            raise ValueError(f"person {pid!r} is missing {missing}")


def reference_rates(household: Mapping[str, Any]) -> dict:
    """Number of single-rate SDA amounts (0, 1 or 2) for every benefit unit.

    The household is everyone in ``household["people"]``. Each benefit unit is
    tested against every other member of the household (spec rules 2 and 3).
    """
    _validate(household)
    people = household["people"]
    result = {}
    assignments = household_carer_assignments(household)
    for bu_id, unit in household["benunits"].items():
        claimant_or_partner = list(unit["claimant_or_partner"])
        outcomes = {
            rates_for_unit(people, claimant_or_partner, cared_for)
            for cared_for in assignments[bu_id]
        }
        # Rule 3 leaves open which qualifying partner an outside carer takes. The
        # law makes that choice immaterial: (b) depends only on how many partners
        # are cared for; (c) can be reached with the residence condition met only
        # when both partners are cared for, and then (c)(iv) fails for either choice.
        # Rule 5's deeming reads only each partner's own inputs, never who is
        # cared for, so it does not change this. Fail loudly if that reasoning
        # is ever wrong.
        if len(outcomes) != 1:
            raise AssertionError(
                f"benefit unit {bu_id!r}: result depends on carer assignment: {outcomes}"
            )
        result[bu_id] = outcomes.pop()
    return result
