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
    for y in (2016, 2019, 2022, 2025):
        homes = [(r, n, e, p, c) for r in ("WALES", "SCOTLAND") for n in (1, 2) for e in ("foster", "dep18") for p in range(14_000, 44_001, 1_500) for c in (2000, 3500)]
        a, b = build(y, homes, False), build(y, homes, True)
        gap = np.abs(a - b).max(axis=0)
        t.append(f"{y}: {len(homes)} homes, {int((gap > 0.02).sum())} differ from the same home without the excluded costs, largest " + " ".join(f"{v[:10]}{np.abs(a[i] - b[i]).max():.2f}" for i, v in enumerate(VS)))
        for r in ("WALES", "SCOTLAND"):
            for n in (1, 2):
                for e in ("foster", "dep18"):
                    ix = [i for i, h in enumerate(homes) if h[0] == r and h[1] == n and h[2] == e and h[4] == 3500]
                    t.append(f"C{y} {r[:2]}{n}{e} " + " ".join(f"{homes[i][3] // 100}:{a[0, i]:.0f}/{a[2, i]:.0f}/{a[4, i]:.0f}" for i in ix))
    pytest.fail("TABLE\n" + "\n".join(t))
