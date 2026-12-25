"""Throwaway look at a few households."""
import numpy as np
import pytest

from policyengine_uk import Simulation

P = "private_pension_income"


@pytest.mark.parametrize("year", [2015, 2022, 2026])
def test_pennies_with_other_kinds_of_income(year):
    rng = np.random.default_rng(1000 + year)
    people, benunits, households, want, info = {}, {}, {}, [], []
    for i in range(400):
        draw = lambda most: int(rng.integers(0, 100 * most)) * int(rng.integers(0, 2))
        e = {k: draw(m) for k, m in {
            "self_employment_income": 30_000, "capital_allowances": 4_000, "loss_relief": 9_000,
            "property_income": 20_000, "state_pension": 12_000, "savings_interest_income": 8_000,
            "dividend_income": 8_000, "charitable_investment_gifts": 6_000, "gift_aid": 3_000, P: 40_000}.items()}
        for k in ("self_employment_income", "property_income"):
            # Less than 1,000 is relieved in full.
            e[k] += 100_100 if e[k] else 0
        net = (max(0, e["self_employment_income"] - e["capital_allowances"] - e["loss_relief"]) + e["property_income"]
               + e["state_pension"] + e["savings_interest_income"] + e["dividend_income"] + e[P])
        net = max(0, net - e["charitable_investment_gifts"])
        hers = max(0, net + int(rng.integers(-1, 2)))
        m = [f"h{i}", f"w{i}"]
        people[m[0]] = {"age": {year: year - 1934}, "gender": {year: "MALE"}} | {k: {year: v / 100} for k, v in e.items()}
        people[m[1]] = {"age": {year: year - 1938}, "gender": {year: "FEMALE"}, P: {year: hers / 100}}
        benunits[f"b{i}"] = {"members": m, "is_married": {year: True}, "claims_married_couples_allowance": {year: True},
                             "married_couples_allowance_goes_to_husband": {year: False}}
        households[f"home{i}"] = {"members": m, "region": {year: str(rng.choice(["LONDON", "SCOTLAND"]))}}
        want.append((net > hers, hers > net))
        info.append((e, net, hers))
    s = Simulation(situation={"people": people, "benunits": benunits, "households": households})
    got = (s.calculate("married_couples_allowance_from_claim", year) > 0).reshape(-1, 2)
    bad = np.flatnonzero((got != np.array(want)).any(axis=1))
    held = s.calculate("net_income", year).reshape(-1, 2)
    assert not len(bad), (len(bad), [(info[k], got[k].tolist(), held[k].tolist()) for k in bad[:3]])
