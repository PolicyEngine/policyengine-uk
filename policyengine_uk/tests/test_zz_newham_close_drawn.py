import numpy as np
import pytest
from policyengine_uk import Simulation

COUNCILS = ["NEWHAM", "MERTON", "KINGSTON_UPON_THAMES", "WESTMINSTER"]
V = "council_tax_reduction_local_working_age_child_amounts"


def homes(year, seed, n=400):
    r = np.random.default_rng(seed)
    people, units, houses, meta = {}, {}, {}, []
    for h in range(n):
        members = []
        council = COUNCILS[0] if r.random() < 0.8 else COUNCILS[r.integers(1, 4)]
        for f in range(r.integers(2, 5)):
            u = f"h{h}f{f}"
            pensioner = r.random() < (0.7 if f == 0 else 0.1)
            adults = 1 + (r.random() < 0.25)
            uc = (not pensioner) and r.random() < 0.3
            mine = []
            for a in range(adults):
                p = {"age": {year: int(r.integers(72, 85) if pensioner else r.integers(25, 60))}}
                p["is_household_head"] = {year: f == 0 and a == 0}
                p["in_HE"] = {year: bool((not pensioner) and r.random() < 0.6)}
                if r.random() < 0.7:
                    p["private_pension_income"] = {year: float(r.integers(0, 16) * 1000)}
                people[f"{u}a{a}"] = p
                mine.append(f"{u}a{a}")
            kids = int(r.integers(0, 4)) if r.random() < 0.6 else 0
            for c in range(kids):
                people[f"{u}c{c}"] = {"age": {year: int(r.integers(0, 16))}, "is_household_head": {year: False}}
                mine.append(f"{u}c{c}")
            units[u] = {
                "members": mine,
                "would_claim_uc": {year: bool(uc)},
                "would_claim_council_tax_reduction": {year: True},
            }
            if f:
                units[u]["liable_for_share_of_household_rent"] = {year: True}
            members += mine
            meta.append((h, council, pensioner, kids))
        houses[f"h{h}"] = {
            "members": members,
            "region": {year: "LONDON"},
            "local_authority": {year: council},
            "tenure_type": {year: "RENT_PRIVATELY"},
            "council_tax": {year: 1800.0},
            "savings": {year: 0.0},
        }
    return {"people": people, "benunits": units, "households": houses}, meta


@pytest.mark.parametrize("year", [2016, 2019, 2024, 2025, 2026])
def test_drawn(year):
    situation, meta = homes(year, year + 7)
    after = Simulation(situation=situation)
    before = Simulation(situation=situation)
    before.set_input(V, year, np.zeros(len(meta)))
    a, b = (np.asarray(s.calculate("council_tax_benefit", year)) for s in (after, before))
    home = np.array([m[0] for m in meta])
    council = np.array([m[1] for m in meta])
    pens = np.asarray(after.calculate("council_tax_reduction_pensioner", year))
    ta, tb = (np.bincount(home, x) for x in (a, b))
    claims = [np.asarray(s.calculate("newham_council_tax_reduction", year)) for s in (after, before)]
    assert (claims[0] >= claims[1] - 0.01).all()
    assert (ta >= tb - 0.01).all() and (ta <= 1800.01).all()
    assert np.allclose(a[pens], b[pens], atol=0.01)
    losers = np.flatnonzero(a < b - 0.01)
    for i in losers:
        same = home == home[i]
        assert council[i] == "NEWHAM" and not pens[i]
        assert (pens & same).any() and ((a > b + 0.01) & same).any()
    print(year, "gain", (a > b + 0.01).sum(), "lose", len(losers), "childless losers", sum(meta[i][3] == 0 for i in losers))
    assert (a > b + 0.01).sum() > 10
    assert len(losers) > 0
    assert sum(meta[i][3] == 0 for i in losers) > 0
