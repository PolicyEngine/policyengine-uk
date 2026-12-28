"""A look at small dividends and interest beside an annual allowance charge."""
import numpy as np
import pytest
from test_zz_check import build, law

from policyengine_uk import Simulation

NATIONS = ["SCOTLAND", "NORTH_EAST", "WALES", "NORTHERN_IRELAND"]


def test_small():
    out = []
    for y, pays in ((2015, [42_100.01, 42_385]), (2016, [42_500.01, 42_750, 43_000, 43_000.01])):
        kinds = [{}] + [{"dividend_income": d} for d in (1, 100, 1_000, 5_000)] + [{"savings_interest_income": i} for i in (1, 100, 400, 500, 501, 600, 1_000)]
        amounts = [(20_000, 40_000), (8_000, 34_000), (4_000, 40_000)]
        people, names = [], []
        for c, e in amounts:
            for k in kinds:
                for p in pays:
                    people.append({"age": 45, "employment_income": p, "personal_pension_contributions": c, "employer_pension_contributions": e, "would_claim_marriage_allowance": False, **k})
        s, _ = build([{"families": [([p], [], {"would_claim_uc": False})], "rent": 0} for p in people], y, NATIONS)
        sim = Simulation(situation=s)
        t = np.asarray(sim.calculate("income_tax", y), dtype=float).reshape(4, -1)
        q = np.asarray(sim.calculate("personal_pension_contributions_tax", y), dtype=float).reshape(4, -1)
        out.append(f"S {y} others same {np.allclose(t[1], t[2])} {np.allclose(t[1], t[3])}")
        n = len(pays)
        for j in range(0, len(people), n):
            p = people[j]
            due = [law(x, y) for x in people[j : j + n]]
            f = lambda x: "/".join("-" if a is None else f"{a:.2f}" for a in x)
            out.append(f"S {y} C{p['personal_pension_contributions']} div {p.get('dividend_income', 0)} int {p.get('savings_interest_income', 0)}: SC {f(t[0][j : j + n])} EN {f(t[1][j : j + n])} LAW {f(due)} charge {f(q[0][j : j + n])}")
    pytest.fail("\n".join(["x"] + out), pytrace=False)
