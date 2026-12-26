import numpy as np
import pytest
from policyengine_uk import Simulation

L = "is_looked_after_by_local_authority"
DED = "council_tax_reduction_working_age_childcare_deduction"
VS = ["universal_credit", DED, "council_tax_reduction", "tax_free_childcare", "household_net_income"]


def build(y, homes, twin):
    P, B, H = {}, {}, {}
    for i, (reg, n, extra, pay, tax) in enumerate(homes):
        ps = [{"age": 35, "employment_income": pay, "weekly_hours": 35}] + ([{"age": 33, "employment_income": 8000, "weekly_hours": 16}] if n == 2 else [])
        ps += [{"age": 6, "childcare_expenses": 2000}]
        cost = 0 if twin else 6000
        ps += [{"age": 3, L: True, "childcare_expenses": cost}] if extra == "foster" else [{"age": 18, "childcare_expenses": cost}]
        m = [f"p{i}_{j}" for j in range(len(ps))]
        for a, f in zip(m, ps):
            P[a] = {k: {y: v} for k, v in f.items()}
        B[f"b{i}"] = {"members": m, "would_claim_uc": {y: True}}
        H[f"h{i}"] = {"members": m, "region": {y: reg}, "council_tax": {y: tax}}
    s = Simulation(situation={"people": P, "benunits": B, "households": H})
    out = []
    for v in VS:
        x = np.asarray(s.calculate(v, y), float)
        if len(x) != len(homes):
            x = np.asarray(s.populations["household"].sum(x), float)
        out.append(x)
    return np.array(out)


def test_table():
    t = []
    for y in range(2016, 2028):
        for r in ("WALES", "SCOTLAND"):
            homes = [(r, n, "foster", p, c) for c in (2000, 3500) for n in (1, 2) for p in range(12_000, 46_001, 500)]
            a, b = build(y, homes, False), build(y, homes, True)
            m = np.abs(a - b).max()
            k = len(homes) // 2
            t.append(f"R{y} {r} twin gap {m:.2f} " + " ".join(f"{a[2, i]:.0f}" for i in range(k)))
            t.append(f"Q{y} {r} " + " ".join(f"{a[2, i]:.0f}" for i in range(k, 2 * k)))
    for y, p, c in ((2016, 23_000, 2000), (2019, 24_500, 2000), (2022, 29_000, 2000), (2025, 32_000, 3500)):
        a = build(y, [("WALES", 1, "foster", p, c)], False)
        t.append(f"X{y} {p} {c}: " + " ".join(f"{v[:22]}={a[i, 0]:.2f}" for i, v in enumerate(VS)))
    pytest.fail("TABLE\n" + "\n".join(t))
