import numpy as np
import pytest

from policyengine_uk import Simulation

AA = "would_receive_aa_or_dla_care_but_for_hospital_stay"
MOD = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
FIRST = "disability_benefit_first_awarded_during_hospital_stay"
LCW = "housing_benefit_claimant_has_limited_capability_for_work"
P = "housing_benefit_hospital_disability_premium"


def renter(people, y, benunit=None):
    names = [f"p{i}" for i in range(len(people))]
    return {
        "people": {n: {a: {y: b} for a, b in f.items()} for n, f in zip(names, people)},
        "benunits": {"b": {"members": names, "would_claim_uc": {y: False}, **{a: {y: v} for a, v in (benunit or {}).items()}}},
        "households": {"h": {"members": names, "country": {y: "ENGLAND"}, "region": {y: "NORTH_WEST"}, "tenure_type": {y: "RENT_FROM_COUNCIL"}, "num_bedrooms": {y: 1}, "rent": {y: 10400}, "savings": {y: 0}}},
    }


def hb(s, y, name="housing_benefit"):
    return round(float(np.asarray(Simulation(situation=s).calculate(name, y))[0]), 2)


@pytest.mark.parametrize("flag", [AA, MOD])
def test_first_award_single(flag):
    p = {"age": 45, "employment_income": 12000, "weekly_hours": 15, "housing_benefit_reported": 5200, "is_liable_for_household_rent": True, flag: True}
    assert hb(renter([{**p, FIRST: True}], 2025), 2025) == 5880.29
    assert hb(renter([{**p, FIRST: False}], 2025), 2025) == 7847.45
    assert hb(renter([p], 2025), 2025) == 7847.45
    # The input alone says nothing.
    q = {k: v for k, v in p.items() if k != flag}
    assert hb(renter([{**q, FIRST: True}], 2025), 2025) == 5880.29


def test_grid_against_the_law():
    """Many homes in one simulation: paras 12 and 13 and 13(9) by hand."""
    rng = np.random.default_rng(3227)
    rates = {2016: (32.25, 45.95), 2025: (43.20, 61.65), 2026: None}
    for y in (2016, 2025, 2026):
        s = {"people": {}, "benunits": {}, "households": {}}
        want = []
        for h in range(1500):
            nation = str(rng.choice(["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]))
            n = int(rng.integers(1, 3))
            names = [f"p{h}_{i}" for i in range(n)]
            ok = False
            for nm in names:
                f = {
                    "age": int(rng.integers(25, 75)),
                    AA: bool(rng.random() < 0.3),
                    MOD: bool(rng.random() < 0.3),
                    FIRST: bool(rng.random() < 0.4),
                    "is_claimant_or_partner": True,
                }
                s["people"][nm] = {a: {y: b} for a, b in f.items()}
                mod = f[MOD] and not (nation == "NORTHERN_IRELAND" and y == 2016)
                f["ok"] = (f[AA] or mod) and not f[FIRST]
                want.append((h, nm, f))
            lcw = bool(rng.random() < 0.2)
            s["benunits"][f"b{h}"] = {"members": names, "would_claim_uc": {y: False}, LCW: {y: lcw}}
            s["households"][f"h{h}"] = {"members": names, "country": {y: nation}, "region": {y: "NORTH_WEST" if nation == "ENGLAND" else nation}}
        sim = Simulation(situation=s)
        got = np.asarray(sim.calculate(P, y))
        old = np.asarray(sim.calculate("has_attained_state_pension_credit_qualifying_age", y))
        pen = np.asarray(sim.calculate("housing_benefit_pension_age_regulations_apply", y))
        order = {nm: i for i, nm in enumerate(s["people"])}
        p = sim.tax_benefit_system.parameters(f"{y}-06-01").gov.dwp.disability_premia
        single, couple = p.disability_single, p.disability_couple
        if rates[y]:
            assert (round(single, 2), round(couple, 2)) == rates[y]
        paid = 0
        for h in range(1500):
            members = [(nm, f) for hh, nm, f in want if hh == h]
            due = (
                any(f["ok"] and not old[order[nm]] for nm, f in members)
                and not pen[h]
                and not s["benunits"][f"b{h}"][LCW][y]
            )
            expected = (couple if len(members) == 2 else single) * 52 * due
            paid += due
            assert got[h] == pytest.approx(expected, abs=0.02), (y, h, members)
        assert paid > 200


def test_draft_figures():
    y = 2025
    a = {"age": 60, "employment_income": 12000, "weekly_hours": 15, "is_liable_for_household_rent": True, "housing_benefit_reported": 5200}
    b = {"age": 58, "private_pension_income": 6000}
    out = [
        hb(renter([a, b], y), y),
        hb(renter([a, {**b, MOD: True}], y), y),
        hb(renter([a, {**b, MOD: True}], y, {LCW: True}), y),
        hb(renter([a, {**b, MOD: True, FIRST: True}], y), y),
        hb(renter([a, {**b, MOD: True, FIRST: True}], y), y, "housing_benefit_severe_disability_premium"),
    ]
    assert out[:4] == [3927.17, 6348.94, 3927.17, 3927.17], out
