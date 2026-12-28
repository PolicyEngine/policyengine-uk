"""A look at the annual allowance charge of people with dividends."""
import numpy as np
import pytest
from test_zz_check import build, law

from policyengine_uk import Simulation

NATIONS = ["SCOTLAND", "NORTH_EAST", "WALES", "NORTHERN_IRELAND"]


def one(pay, c, e, **x):
    return {"age": 45, "employment_income": pay, "personal_pension_contributions": c, "employer_pension_contributions": e, "would_claim_marriage_allowance": False, **x}


def tax(people, y, v="income_tax"):
    s, _ = build([{"families": [([p], [], {"would_claim_uc": False})], "rent": 0} for p in people], y, NATIONS)
    x = np.asarray(Simulation(situation=s).calculate(v, y), dtype=float)
    return x.reshape(4, len(people))


def test_dividends():
    out = []
    for y, pa, lim in ((2015, 10_600, 31_785), (2016, 11_000, 32_000), (2017, 11_500, 33_500)):
        pays = [pa + 31_400, pa + 31_500, pa + 31_500.01, pa + 31_501, pa + 31_600, pa + 31_700, pa + lim - 0.01, pa + lim, pa + lim + 0.01, pa + lim + 1, pa + lim + 100]
        for name, more in (("div 15000", {"dividend_income": 15_000}), ("div 5000", {"dividend_income": 5_000}), ("div 1000", {"dividend_income": 1_000}), ("div 15000 int 1000", {"dividend_income": 15_000, "savings_interest_income": 1_000}), ("int 15000", {"savings_interest_income": 15_000}), ("none", {})):
            for c, e in ((20_000, 40_000), (8_000, 34_000), (20_000, 0)):
                people = [one(p, c, e, **more) for p in pays]
                t = tax(people, y)
                due = [law(p, y) if y == 2016 else None for p in people]
                out.append(f"V {y} {name} {c}+{e} SC {[round(a, 2) for a in t[0]]} others same {np.allclose(t[1], t[2]) and np.allclose(t[1], t[3])}")
                out.append(f"v {y} {name} {c}+{e} EN {[round(a, 2) for a in t[1]]}")
                if y == 2016:
                    out.append(f"w {y} {name} {c}+{e} LAW {[round(a, 2) for a in due]}")
    pytest.fail("\n".join(["x"] + out), pytrace=False)
