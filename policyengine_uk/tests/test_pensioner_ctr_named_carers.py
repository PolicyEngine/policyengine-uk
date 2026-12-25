"""Hospital stays and paid carers in pensioner Council Tax Reduction."""

from itertools import permutations

import pytest
from hypothesis import example, given, strategies as st

from policyengine_uk import Simulation
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._hospital_stay import (
    _match_carers,
)

CARER_STOPPED = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
CARED_FOR = "is_cared_for_by_carer_benefit_recipient"


def welsh_home(reverse, explicit, age):
    pensioner = {
        "state_pension": 14000,
        "aa_category": "HIGHER",
        "has_uc_award_with_carer_element": False,
    }
    resident = {"pip_dl_category": "STANDARD", "has_uc_award_with_carer_element": False}
    people = {
        "A": dict(pensioner, age=80, **{CARER_STOPPED: True, CARED_FOR: False}),
        "B": dict(pensioner, age=78, **{CARED_FOR: True}),
    }
    others = {
        "C": dict(
            resident, age=age, receives_carer_support_payment=True, **{CARED_FOR: True}
        ),
        "D": dict(
            resident, age=42, receives_carers_allowance=True, **{CARED_FOR: False}
        ),
    }
    others["C"]["carer_benefit_for_caring_for_this_person"] = "CARERS_ALLOWANCE"
    if explicit:
        people["B"]["carer_benefit_for_caring_for_this_person"] = (
            "CARER_SUPPORT_PAYMENT"
        )
    order = "DC" if reverse else "CD"
    people.update((name, others[name]) for name in order)
    return Simulation(
        situation={
            "people": {
                name: {key: {2026: value} for key, value in facts.items()}
                for name, facts in people.items()
            },
            "benunits": {
                "couple": {"members": ["A", "B"]},
                **{
                    name + "_unit": {"members": [name], "would_claim_uc": {2026: False}}
                    for name in order
                },
            },
            "households": {
                "home": {
                    "members": list(people),
                    "country": {2026: "WALES"},
                    "region": {2026: "WALES"},
                    "tenure_type": {2026: "OWNED_OUTRIGHT"},
                    "council_tax": {2026: 2000},
                    "savings": {2026: 0},
                }
            },
        }
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("explicit", [False, True])
@pytest.mark.parametrize("age", [40, 81])
def test_welsh_couple_with_two_resident_carers(reverse, explicit, age):
    # WSI 2013/3029 Sch 2 para 6. D's allowance is for C. C's support
    # payment for B is unlisted, so only A's stopped carer counts.
    sim = welsh_home(reverse, explicit, age)
    premium = 86.05 * 52
    amount = 383.35 * 52 + premium
    if age == 81:
        # The older resident can become the council tax applicant.
        assert sim.calculate(
            "council_tax_reduction_pensioner_severe_disability_premium", 2026
        )[0] == pytest.approx(premium, abs=0.01)
        return
    award = 2000 - 0.2 * (28000 - 572 - amount)
    for suffix, expected in [
        ("_pensioner_severe_disability_premium", premium),
        ("_applicable_amount", amount),
        ("", award),
    ]:
        assert sim.calculate("council_tax_reduction" + suffix, 2026)[
            0
        ] == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("ages", [(80, 78), (78, 80)])
def test_names_do_not_decide_who_gets_the_listed_carer(ages):
    """A Welsh couple's partner and a resident are both named as cared for, and
    nothing says by whom. One of the two carers at home gets Carer's Allowance and
    the other Carer Support Payment, which Wales doesn't list. Either could care for
    the partner. The couple come before the resident, and keep the single rate:
    2,000 - 20% * (28,000 - 572 - (383.35 + 86.05) * 52) = 1,396.16."""
    pensioner = {"state_pension": 14000, "aa_category": "HIGHER", CARED_FOR: False}
    resident = {"age": 40, "pip_dl_category": "STANDARD", CARED_FOR: False}
    facts = {
        "patient": {**pensioner, "age": ages[0], CARER_STOPPED: True},
        "partner": {**pensioner, "age": ages[1], CARED_FOR: True},
        "resident": {**resident, CARED_FOR: True},
        "allowance": {**resident, "receives_carers_allowance": True},
        "support": {**resident, "receives_carer_support_payment": True},
    }
    situation = {"people": {}, "benunits": {}, "households": {}}
    homes = []
    # Every way of naming the four who could be matched, in both orders of entry.
    for letters in permutations("abcd"):
        for step in (1, -1):
            home = f"home_{len(homes)}"
            homes.append(home)
            names = dict(zip(("partner", "resident", "allowance", "support"), letters))
            names = {role: f"{names.get(role, 'e')}_{home}" for role in facts}
            for role in list(facts)[::step]:
                situation["people"][names[role]] = {
                    name: {2026: value} for name, value in facts[role].items()
                }
            couple = [names["patient"], names["partner"]][::step]
            others = [names[role] for role in ("resident", "allowance", "support")]
            situation["benunits"][home + "_couple"] = {"members": couple}
            for name in others[::step]:
                situation["benunits"][name + "_unit"] = {
                    "members": [name],
                    "would_claim_uc": {2026: False},
                }
            situation["households"][home] = {
                "members": list(names.values()),
                "country": {2026: "WALES"},
                "region": {2026: "WALES"},
                "tenure_type": {2026: "OWNED_OUTRIGHT"},
                "council_tax": {2026: 2000},
                "savings": {2026: 0},
            }
    sim = Simulation(situation=situation)
    reductions = dict(
        zip(
            situation["benunits"],
            sim.calculate("council_tax_reduction", 2026),
            strict=True,
        )
    )
    for home in homes:
        assert reductions[home + "_couple"] == pytest.approx(1396.16, abs=0.01), home


def best_score(wanted, paid):
    """Enumerate every legal assignment, including unmatched people."""
    if not wanted:
        return (0, 0)
    target, *rest = wanted
    remaining = {i: wanted[i] for i in rest}
    scores = [best_score(remaining, paid)]
    for carer, benefit in paid.items():
        if target != carer and wanted[target] in (None, benefit):
            stated, total = best_score(
                remaining, {i: b for i, b in paid.items() if i != carer}
            )
            scores.append((stated + (wanted[target] is not None), total + 1))
    return max(scores)


@given(
    st.lists(
        st.tuples(st.booleans(), st.integers(0, 3), st.integers(0, 3)),
        min_size=1,
        max_size=6,
    )
)
@example([(True, 1, 0), (True, 0, 3), (False, 0, 1)])
@example([(True, 0, 0), (True, 0, 3), (False, 0, 1)])
def test_matches_agree_with_exhaustive_search(home):
    # Zero denotes an unspecified request or no award. 1, 2 and 3 stand
    # for allowance, UC carer element and support payment respectively.
    wanted = {i: request or None for i, (named, request, _) in enumerate(home) if named}
    paid = {i: award for i, (_, _, award) in enumerate(home) if award}
    listed = [award != 3 for _, _, award in home]
    ids = list(range(len(home)))
    matches = _match_carers(wanted, paid, listed, ids)
    assert len(set(matches.values())) == len(matches)
    for target, carer in matches.items():
        assert target != carer
        assert wanted[target] in (None, paid[carer])
    assert (sum(wanted[i] is not None for i in matches), len(matches)) == best_score(
        wanted, paid
    )

    reverse = ids[::-1]
    reordered = _match_carers(
        {j: wanted[i] for j, i in enumerate(reverse) if i in wanted},
        {j: paid[i] for j, i in enumerate(reverse) if i in paid},
        listed[::-1],
        reverse,
    )
    assert {reverse[i]: reverse[j] for i, j in reordered.items()} == matches


def test_hospital_carer_documentation_distinguishes_shared_attribution():
    from policyengine_uk.variables.household.demographic.would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay import (
        would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay as stopped,
    )

    doc = stopped.documentation.lower()
    assert "shared attribution" in doc
    assert "pensioner council tax reduction excludes the patient" in doc
