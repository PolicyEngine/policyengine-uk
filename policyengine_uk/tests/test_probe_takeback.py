import random
REG = ["LONDON", "NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def pension(year, n=250):
    r = random.Random(3472)
    P, B, H, F = {}, {}, {}, []
    for i in range(n):
        ages = r.choice([(80, 67), (76, 71), (85, 72), (78, 77), (72, 70), (68, 60), (79,), (68,)])
        m = []
        for j, a in enumerate(ages):
            k = f"a{i}_{j}"
            m.append(k)
            P[k] = {"age": {year: a}, "state_pension_reported": {year: r.choice([0, 6000, 9000, 11500])}, "private_pension_income": {year: r.choice([0, 2000, 5000, 9000, 20000])}}
        B[f"b{i}"] = {"members": m[:], "would_claim_pc": {year: True}, "would_claim_housing_benefit": {year: True}}
        son = r.random() < 0.25
        if son:
            m.append(f"s{i}")
            P[f"s{i}"] = {"age": {year: 40}, "employment_income": {year: 25000}}
            B[f"t{i}"] = {"members": [f"s{i}"], "would_claim_uc": {year: False}}
        sav, rent = r.choice([0, 0, 8000, 14000, 20000]), r.choice([0, 5000, 8000])
        H[f"h{i}"] = {"members": m, "region": {year: REG[i % 5]}, "tenure_type": {year: "RENT_FROM_COUNCIL" if rent else "OWNED_OUTRIGHT"}, "rent": {year: rent}, "savings": {year: sav}}
        # The savings are the pensioners' own.
        B[f"b{i}"]["benunit_reported_capital"] = {year: sav}
        if son:
            B[f"t{i}"]["benunit_reported_capital"] = {year: 0}
        F.append((ages, son, sav, rent, REG[i % 5]))
    return dict(people=P, benunits=B, households=H), F




import numpy as np
from policyengine_uk import Simulation


def test_probe():
    for year in (2018, 2023, 2026):
        s = Simulation(situation=pension(year)[0])
        for v in ("household_net_income", "savings_credit"):
            x = np.asarray(s.calculate(v, year, map_to="household"), dtype=float)
            for a in range(0, len(x), 50):
                print("ROW", v[:3], year, a, ",".join(f"{z:.0f}" for z in x[a : a + 50]))
    assert False
