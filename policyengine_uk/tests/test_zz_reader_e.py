"""Throwaway table for a review: not for merging."""
import random
from fractions import Fraction

import numpy as np
import pytest

from policyengine_uk import Simulation

COND = "wales_childcare_offer_parent_condition"


@pytest.mark.parametrize("year", [2027, 2028])
def test_fractions(year):
    rng = random.Random(5 + year)
    homes = []
    for _ in range(700):
        first = dict(age=40)
        kind = rng.choice(["pip", "dla", "none"])
        if kind == "pip":
            first.update(pip_dl_category=rng.choice(["NONE", "STANDARD", "ENHANCED"]), pip_m_category=rng.choice(["STANDARD", "ENHANCED"]))
        if kind == "dla":
            first.update(dla_sc_category=rng.choice(["NONE", "LOWER", "MIDDLE", "HIGHER"]), dla_m_category=rng.choice(["LOWER", "HIGHER"]))
        homes.append((first, rng.choice([0, 0, 1.0, 1234.56, 20000.01]), rng.random() < .5, rng.choice([1, 2, 4]), kind == "none" or rng.random() < .5))

    def build(pays):
        P, B, H = {}, {}, {}
        for h, ((f, interest, two, n, cb), pay) in enumerate(zip(homes, pays)):
            m = [f"a{h}"]
            P[m[0]] = {k: {year: v} for k, v in dict(f, employment_income=pay, savings_interest_income=interest).items()}
            if two:
                m.append(f"b{h}")
                P[m[1]] = {"age": {year: 38}, "employment_income": {year: 20000}}
            for i in range(n):
                m.append(f"c{h}_{i}")
                P[m[-1]] = {"age": {year: 3 if i == 0 else 8}}
            B[f"u{h}"] = {"members": m, "would_claim_uc": {year: False}, "would_claim_child_benefit": {year: cb}}
            H[f"h{h}"] = {"members": m, "region": {year: "WALES"}}
        return Simulation(situation={"people": P, "benunits": B, "households": H})

    s = build([50000.0] * len(homes))
    p = s.tax_benefit_system.parameters(f"{year}-04-30").gov
    cbp = p.hmrc.child_benefit.amount
    pip, dla = p.dwp.pip, p.dwp.dla
    first = np.cumsum([0] + [1 + t + n for _, _, t, n, _ in homes[:-1]])
    read = {v: np.asarray(s.calculate(v, year), float) for v in ("pip", "dla", "child_benefit")}
    W = {"pip_dl_category": pip.daily_living, "pip_m_category": pip.mobility, "dla_sc_category": dla.self_care, "dla_m_category": dla.mobility}
    exact, off = [], 0
    for h, (f, interest, two, n, cb) in enumerate(homes):
        own = sum(Fraction(float(getattr(W[k], v.lower()))) * 52 for k, v in f.items() if k in W and v != "NONE")
        ben = Fraction(float(cbp.eldest) + (n - 1) * float(cbp.additional)) * 52 if cb else Fraction(0)
        off += abs(float(own) - read["pip"][first[h]] - read["dla"][first[h]]) > .01 or abs(float(ben) - read["child_benefit"][h]) > .01
        exact.append(own + ben / (2 if two else 1) + Fraction(str(interest)))
    n = bad = 0
    margins = []
    for d in (0, 1):
        pays = [(int((100000 - e) * 100) + d) / 100 for e in exact]
        got = np.asarray(build(pays).calculate(COND, year))[first]
        for e, pay, g, home in zip(exact, pays, got, homes):
            t = float(e + Fraction(str(pay)) - 100000)
            n += 1
            if (t <= 1e-7) != g:
                bad += 1
                margins.append((round(t, 6), bool(g), home))
    margins.sort(key=lambda x: -abs(x[0]))
    pytest.fail(f"F{year} n {n} parameter mismatch {off} wrong {bad} largest {margins[:3]}")
