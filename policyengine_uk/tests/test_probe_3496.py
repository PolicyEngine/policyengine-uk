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
    import hashlib
    for year in (2015, 2016, 2017, 2026):
        s = Simulation(situation=homes(year)); reg = s.calculate("region", year)
        for v in ("uc_work_allowance", "universal_credit", "household_net_income", "gov_balance"):
            x = np.asarray(s.calculate(v, year), dtype=np.float64)
            h = np.asarray(s.calculate(v, year, map_to="household"), dtype=np.float64) if len(x) != len(reg) else x
            ni = np.arange(len(h)) % 2 == 1
            for name, k in (("NI", ni), ("GB", ~ni)):
                y = np.round(h[k], 2) + 0.0
                print("ROW", year, v, name, len(y), hashlib.sha256(y.tobytes()).hexdigest()[:16], round(float(y.sum()), 2))
    assert False
