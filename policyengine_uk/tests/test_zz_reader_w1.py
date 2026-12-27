import random
import numpy as np
import pytest
from policyengine_uk import Simulation

X = "uc_young_adult_housing_costs_excluded"
OUT = ["uc_housing_costs_element", "uc_maximum_amount", "universal_credit", "benefit_cap_reduction", "housing_benefit",
       "council_tax_benefit", "council_tax_less_benefit", "household_benefits", "household_tax", "household_net_income"]


def test_table():
    lines = []
    for y in (2016, 2017, 2018):
        r = random.Random(y)
        def sim(flag, r):
            P, B, H = {}, {}, {}
            for i in range(200):
                P[f"p{i}"] = {"age": {y: r.randint(18, 21)}, "is_claimant_or_partner": {y: True},
                              "employment_income": {y: r.choice([0, r.uniform(0, 4_600)])}}
                B[f"b{i}"] = {"members": [f"p{i}"], "would_claim_uc": {y: True}, X: {y: flag}}
                H[f"h{i}"] = {"members": [f"p{i}"], "tenure_type": {y: "RENT_FROM_COUNCIL"},
                              "region": {y: ["LONDON", "NORTH_WEST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"][i % 5]},
                              "rent": {y: r.uniform(3_000, 10_800)}, "council_tax": {y: r.choice([0, 900, 1_500])}}
            return Simulation(situation={"people": P, "benunits": B, "households": H})
        s = random.Random(y)
        a, b = sim(False, random.Random(y)), sim(True, random.Random(y))
        for n in OUT:
            try:
                d = np.asarray(b.calculate(n, y), float) - np.asarray(a.calculate(n, y), float)
            except Exception as e:
                lines.append(f"{y} {n}: {type(e).__name__}")
                continue
            up, down = d > .005, d < -.005
            where = sorted({["LON", "NW", "SCO", "WAL", "NI"][i % 5] for i in np.where(up)[0]})
            lines.append(f"{y} {n}: falls {down.sum()} by up to {-d.min():.2f}; rises {up.sum()} by up to {d.max():.2f} {where}")
    pytest.fail("\n".join(lines))
