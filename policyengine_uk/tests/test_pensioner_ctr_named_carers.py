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
    reductions = sim.calculate("council_tax_reduction", 2026)
    for home, reduction in zip(homes, reductions, strict=True):
        assert reduction == pytest.approx(1396.16, abs=0.01), home


@pytest.mark.parametrize(
    "nation, year, single_rate",
    [
        ("ENGLAND", 2015, 61.85),
        ("SCOTLAND", 2015, 61.85),
        ("WALES", 2016, 61.85),
        ("WALES", 2017, 62.45),
    ],
)
def test_a_residents_carer_does_not_move_to_the_couple_before_the_element_is_listed(
    nation, year, single_rate
):
    """A resident couple are both stated to have a carer on the carer element, and one
    of them gets Carer's Allowance. Nobody is named, so nothing says that the allowance
    is for the pensioner whose partner is in hospital. The pensioners get the single
    rate in the last year without the element and in the first year with it."""
    pensioner = {"aa_category": "HIGHER"}
    resident = {
        "aa_category": "HIGHER",
        "carer_benefit_for_caring_for_this_person": "UNIVERSAL_CREDIT_CARER_ELEMENT",
    }
    people = {
        "A": {**pensioner, "age": 80, CARER_STOPPED: True},
        "B": {**pensioner, "age": 78},
        "C": {**resident, "age": 45},
        "D": {**resident, "age": 44, "receives_carers_allowance": True},
    }
    sim = Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in facts.items()}
                for name, facts in people.items()
            },
            "benunits": {
                "pensioners": {"members": ["A", "B"]},
                "residents": {"members": ["C", "D"], "would_claim_uc": {year: False}},
            },
            "households": {
                "home": {
                    "members": list(people),
                    "country": {year: nation},
                    "region": {year: "SOUTH_EAST" if nation == "ENGLAND" else nation},
                }
            },
        }
    )
    premium = sim.calculate(
        "council_tax_reduction_pensioner_severe_disability_premium", year
    )[0]
    assert premium == pytest.approx(single_rate * 52, abs=0.01)


def reduction_and_premium(nation, year, pension, partner, residents, units):
    """The Council Tax Reduction and severe disability premium of a couple aged 80
    and 78 on Attendance Allowance. The elder's carer's benefit stopped in hospital.
    ``partner`` adds to the younger one's facts. ``units`` groups the residents."""
    couple = {"aa_category": "HIGHER", "state_pension": pension}
    people = {
        "A": {**couple, "age": 80, CARER_STOPPED: True, CARED_FOR: False},
        "B": {**couple, "age": 78, CARED_FOR: True, **partner},
    }
    for name, facts in residents.items():
        people[name] = {"pip_dl_category": "STANDARD", CARED_FOR: False, **facts}
    sim = Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in facts.items()}
                for name, facts in people.items()
            },
            "benunits": {
                "AB": {"members": ["A", "B"]},
                **{
                    unit: {"members": list(unit), "would_claim_uc": {year: False}}
                    for unit in units
                },
            },
            "households": {
                "home": {
                    "members": list(people),
                    "country": {year: nation},
                    "region": {year: "SOUTH_EAST" if nation == "ENGLAND" else nation},
                    "tenure_type": {year: "OWNED_OUTRIGHT"},
                    "council_tax": {year: 2000},
                    "savings": {year: 0},
                }
            },
        }
    )
    return [
        sim.calculate("council_tax_reduction" + suffix, year)[0]
        for suffix in ("", "_pensioner_severe_disability_premium")
    ]


@pytest.mark.parametrize("units", [("CD",), ("C", "D")])
@pytest.mark.parametrize(
    "nation, year, reduction",
    [("ENGLAND", 2015, 857.56), ("SCOTLAND", 2015, 857.56), ("WALES", 2016, 867.16)],
)
def test_a_resident_couples_two_carers_before_the_element_is_listed(
    nation, year, reduction, units
):
    """B and D are both named as cared for. C gets Carer's Allowance and D gets the
    carer element, which the scheme doesn't list yet. C can care for D and D for B, so
    the pensioners get the single rate, £61.85 a week. That is so whether C and D are a
    couple or two single people. In England in 2015: 2,000 - 20% * (22,000 - 160 -
    (248.30 + 61.85) * 52) = 857.56."""
    residents = {
        "C": {"age": 40, "receives_carers_allowance": True},
        "D": {"age": 40, "has_uc_award_with_carer_element": True, CARED_FOR: True},
    }
    result = reduction_and_premium(nation, year, 11000, {}, residents, units)
    assert result == pytest.approx([reduction, 61.85 * 52], abs=0.01)


def test_a_spare_unlisted_carer_leaves_the_couple_the_single_rate():
    """England didn't list Carer Support Payment in 2023. B, D and E are named as
    cared for. C, who isn't, gets that payment and can care for B, while D and E, on
    Carer's Allowance, care for each other. B gets the payment too, so the applicable
    amount has a carer premium: 2,000 - 20% * (28,000 - 572 - (324.70 + 42.75 + 76.40)
    * 52) = 1,130.44."""
    support_payment = {"receives_carer_support_payment": True}
    allowance = {"receives_carers_allowance": True, CARED_FOR: True}
    residents = {
        "C": {"age": 60, **support_payment},
        "D": {"age": 50, **allowance},
        "E": {"age": 40, **allowance},
    }
    result = reduction_and_premium(
        "ENGLAND", 2023, 14000, support_payment, residents, ("C", "D", "E")
    )
    assert result == pytest.approx([1130.44, 76.40 * 52], abs=0.01)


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
# The couple's second exchange must not undo the first.
@example([(True, 0, 2), (True, 0, 3), (True, 0, 1), (True, 0, 1), (True, 0, 2)])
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

    # For a couple, here the first two people, the match is just as full, uses as many
    # listed carers and gives the couple no more of them.
    kept = _match_carers(wanted, paid, listed, ids, couple=(0, 1))
    assert len(set(kept.values())) == len(kept)
    for target, carer in kept.items():
        assert target != carer
        assert wanted[target] in (None, paid[carer])
    assert kept.keys() == matches.keys()
    assert sum(listed[i] for i in kept.values()) == sum(
        listed[i] for i in matches.values()
    )

    def couples_listed(match):
        return sum(listed[match[i]] for i in (0, 1) if i in match)

    assert couples_listed(kept) <= couples_listed(matches)

    reverse = ids[::-1]
    reordered = _match_carers(
        {j: wanted[i] for j, i in enumerate(reverse) if i in wanted},
        {j: paid[i] for j, i in enumerate(reverse) if i in paid},
        listed[::-1],
        reverse,
    )
    assert {reverse[i]: reverse[j] for i, j in reordered.items()} == matches


@pytest.mark.parametrize("order", list(permutations(range(3))))
def test_a_ring_of_carers_leaves_the_couple_the_unlisted_one(order):
    """The partner and two residents are all named, and each is a carer: two on Carer's
    Allowance and one resident on an unlisted benefit. They can care for one another in
    two ways, and in one of them the unlisted carer is the partner's."""
    wanted = {0: None, 1: None, 2: None}
    paid = {0: 1, 1: 1, 2: 3}
    match = _match_carers(wanted, paid, [True, True, False], order, couple=(0,))
    assert match == {0: 2, 1: 0, 2: 1}


def test_hospital_carer_documentation_distinguishes_shared_attribution():
    from policyengine_uk.variables.household.demographic.would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay import (
        would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay as stopped,
    )

    doc = stopped.documentation.lower()
    assert "shared attribution" in doc
    assert "pensioner council tax reduction excludes the patient" in doc
