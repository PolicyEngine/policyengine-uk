"""Checker's throwaway probe: couples whose report main already uses, and the £82,000 couple."""
import numpy as np
import pytest
from policyengine_uk import Simulation

def sim(homes, year, claims):
    people, benunits, households = {}, {}, {}
    for n, home in enumerate(homes):
        m = []
        for k, p in enumerate([*home, {"age": 5}]):
            people[f"p{n}_{k}"] = {a: {year: v} for a, v in p.items()}
            m.append(f"p{n}_{k}")
        benunits[f"b{n}"] = {"members": m, "would_claim_uc": {year: False}, "would_claim_pc": {year: False}, "is_married": {year: False}, "would_claim_child_benefit": {year: claims}}
        households[f"h{n}"] = {"members": m, "region": {year: "LONDON"}, "local_authority": {year: "MERTON"}, "tenure_type": {year: "RENT_FROM_COUNCIL"}, "rent": {year: 10_400}}
    return Simulation(situation={"people": people, "benunits": benunits, "households": households})

def test_figures():
    rng = np.random.default_rng(11)
    r = lambda lo, hi, ch=1: float(round(rng.uniform(lo, hi), 2)) if rng.random() < ch else 0.0
    homes = [[{"age": 55, "employment_income": 82_000.0, "employment_income_tax_paid": 22_232.0}, {"age": 55, "private_pension_income": 70_000.0}]]
    for i in range(1_500):
        a = {"age": 50, "employment_income": r(1, 95_000), "weekly_hours": 25}
        a["employment_income_tax_paid"] = round(a["employment_income"] * float(rng.choice([0, .1, .3])), 2)
        if rng.random() < .3:
            a["personal_pension_contributions"] = r(1, 30_000)
        b = {"age": 51, "employment_income": r(1, 60_000, .5), "private_pension_income": r(1, 95_000, .8), "personal_pension_contributions": r(1, 20_000, .3)}
        homes.append([a, b])
    out = {}
    for v, y in (("housing_benefit_applicable_income", 2024), ("income_support_applicable_income", 2024), ("council_tax_reduction_applicable_income", 2026)):
        res = []
        for c in (False, True):
            s = sim(homes, y, c)
            res.append(np.asarray(s.calculate(v, y), float))
            charge = np.asarray(s.calculate("CB_HITC", y)).reshape(-1, 3)
        # couples where the person with the report bears no charge
        free = charge[:, 0] == 0
        diff = np.round(res[0] - res[1], 1)
        out[v[:7]] = dict(couple82=[round(float(x[0]), 2) for x in res], n_free=int(free.sum()), negative=int((diff[free] < -.5).sum()), negative_all=int((diff < -.5).sum()), checksum=round(float(res[1][free].sum()), 1), all=round(float(res[1].sum()), 1))
    pytest.fail("\n".join(["FIGURES"] + [f"{k}: {v}" for k, v in out.items()]), pytrace=False)
