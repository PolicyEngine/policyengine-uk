import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_ni_tenant_counts import shared_home

Y = 2026


@pytest.mark.parametrize(
    "key, sizes, shares, names, claim, child",
    [
        ("N3", "222", (1 / 3,) * 3, (2, 1, 1), 0, 0),
        ("F1", "22", (1 / 3, 2 / 3), (1, 1), 1, None),
        ("N1", "12", (1 / 3, 2 / 3), (1, 1), 1, None),
        ("N2", "22", (0.5, 0.5), (2, 1), 0, 0),
        ("N4", "122", (0.2, 0.4, 0.4), (1, 1, 1), 1, None),
        ("N6", "112", (None, 0.25, None), (1, 1, 0), 0, 0),
    ],
)
def test_partly_named(key, sizes, shares, names, claim, child):
    s = shared_home(list(map(int, sizes)), shares, names, claim, child)
    if shares[0] is None:
        s = shared_home(list(map(int, sizes)), (0.0, *shares[1:]), names, claim, child)
        del s["benunits"]["f0"]["share_of_household_rent"]
        for p in ("p2_0", "p2_1"):
            s["people"][p].pop("is_liable_for_household_rent", None)
    got = Simulation(situation=s).calculate("uc_eligible_rent", Y)
    pytest.fail(f"RESULT {key} {got}")


@pytest.mark.parametrize("child_first", [True, False])
def test_child_elsewhere(child_first):
    p = {
        "ann": {"age": {Y: 30}, "is_household_head": {Y: True}, "is_liable_for_household_rent": {Y: True}},
        "cal": {"age": {Y: 6}, "is_liable_for_household_rent": {Y: False}},
        "kim": {"age": {Y: 7}, "is_liable_for_household_rent": {Y: False}},
        "ben": {"age": {Y: 35}, "is_liable_for_household_rent": {Y: True}},
        "gran": {"age": {Y: 70}, "is_household_head": {Y: True}, "is_liable_for_household_rent": {Y: True}},
    }
    if not child_first:
        p = {k: p[k] for k in ("ann", "cal", "ben", "kim", "gran")}
    no = {"would_claim_uc": {Y: False}, "would_claim_uc_at_legacy_closure": {Y: False}}
    yes = {"would_claim_uc": {Y: True}, "would_claim_uc_at_legacy_closure": {Y: True}}
    s = {
        "people": p,
        "benunits": {
            "a": {"members": ["ann", "cal"], **yes},
            "b": {"members": ["kim", "ben"] if child_first else ["ben", "kim"], **no},
            "g": {"members": ["gran"], **no},
        },
        "households": {
            "home": {"members": ["ann", "cal", "ben"], "country": {Y: "NORTHERN_IRELAND"}, "tenure_type": {Y: "RENT_FROM_COUNCIL"}, "rent": {Y: 12000}},
            "away": {"members": ["kim", "gran"], "country": {Y: "NORTHERN_IRELAND"}, "tenure_type": {Y: "OWNED_OUTRIGHT"}, "rent": {Y: 0}},
        },
    }
    got = Simulation(situation=s).calculate("uc_eligible_rent", Y)
    pytest.fail(f"RESULT child_first={child_first} {got}")
