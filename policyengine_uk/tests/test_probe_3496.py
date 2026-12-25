import json, random
import numpy as np
from policyengine_uk import Simulation

def homes(year, n=400):
    r = random.Random(3496); P, B, H = {}, {}, {}
    for i in range(n):
        region = "NORTHERN_IRELAND" if i % 2 else ["LONDON", "WALES", "SCOTLAND", "NORTH_EAST"][i // 2 % 4]
        m = []; fams = []
        for f in range(r.choice([1, 1, 2])):
            mm = []
            for a in range(r.choice([1, 2])):
                k = f"a{i}_{f}_{a}"; mm.append(k)
                P[k] = {"age": {year: r.randint(19, 62)}, "employment_income": {year: r.choice([0, 0, 3000, 5000, 9000, 12000, 20000])}, "uc_limited_capability_for_work": {year: r.random() < .15}, "self_employment_income": {year: r.choice([0, 0, 0, 4000])}}
            for c in range(r.choice([0, 0, 1, 2, 3])):
                k = f"c{i}_{f}_{c}"; mm.append(k); P[k] = {"age": {year: r.randint(0, 15)}}
            B[f"b{i}_{f}"] = {"members": mm, "would_claim_uc": {year: r.random() < .85}}; m += mm
        H[f"h{i}"] = {"members": m, "region": {year: region}, "tenure_type": {year: "RENT_FROM_COUNCIL"}, "rent": {year: r.choice([0, 0, 4000, 8000])}}
    return dict(people=P, benunits=B, households=H)

def test_probe():
    for year in (2015, 2016, 2017, 2026):
        s = Simulation(situation=homes(year))
        for v in ("uc_work_allowance", "universal_credit", "household_net_income", "gov_balance"):
            x = np.asarray(s.calculate(v, year), dtype=float); print("ROW", year, v, json.dumps([round(float(z), 3) for z in x]))
    assert False
