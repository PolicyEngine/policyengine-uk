import random
import numpy as np
import pytest
from policyengine_uk import Simulation

# main, additional, primary threshold (year), upper limit, employer rate, secondary threshold; ordinary then director
O = {2021: (.12, .02, 184 * 52, 967 * 52, .138, 170 * 52), 2022: (.1325, (7 * .0325 + 5 * .02) / 12, 190 * 52, 967 * 52, .1505, 175 * 52), 2023: (.12, .02, 241.73 * 52, 966.73 * 52, .138, 175 * 52), 2024: (.08, .02, 241.73 * 52, 966.73 * 52, .138, 175 * 52), 2026: (.08, .02, 241.73 * 52, 966.73 * 52, .15, 96.15 * 52)}
D = {2022: (.1273, .0273, 11908, 50270, .1453), 2023: (.115, .02, 12570, 50270, .138)}


def draw(year):
    q = random.Random(year); out = []
    for _ in range(300):
        pay = q.choice([0, 9100, 9100.01, 9880, 11908, 11908.01, 12570, 12570.01, 13000, 30000, 50270, 50270.01, 60000, 125140, 250000, q.randrange(0, 9000000) / 100])
        out.append((pay, q.random() < .5, q.choice([40, 40, 40, 15, 70])))
    return out


@pytest.mark.parametrize("year", list(O))
def test_law(year):
    R = draw(year)
    P = {f"p{i}": {"age": {year: a}, "employment_income": {year: pay}, "is_full_year_category_a_director": {year: d}} for i, (pay, d, a) in enumerate(R)}
    # everyone in households of three
    G = [list(P)[i:i + 3] for i in range(0, len(P), 3)]
    sim = Simulation(situation=dict(people=P, benunits={k: {"members": [k]} for k in P}, households={f"h{i}": {"members": g, "region": {year: "LONDON"}} for i, g in enumerate(G)}))
    ee = sim.calculate("ni_class_1_employee", year).astype(float); er = sim.calculate("ni_class_1_employer", year).astype(float)
    esa = sim.calculate("esa_exempt_work_earnings", year).astype(float); tax = sim.calculate("income_tax", year).astype(float)
    base = sim.calculate("baseline_employer_cost", year).astype(float)
    pos = {p: j for j, p in enumerate(sim.populations["person"].ids)}
    out = []; n = 0
    for i, (pay, d, a) in enumerate(R):
        o = O[year]; m = D[year] if d and year in D else o; j = pos[f"p{i}"]
        e = m[0] * max(0, min(pay, m[3]) - m[2]) + m[1] * max(0, pay - m[3]); f = m[4] * max(0, pay - o[5])
        e = e if 16 <= a < 66 else 0; f = f if a >= 16 else None
        w = (pay - tax[j] - e) / 52
        if abs(ee[j] - e) > .6 or (f is not None and abs(er[j] - f) > .6) or (a == 40 and pay < 50000 and abs(esa[j] - w) > .02) or (f is not None and abs(base[j] - pay - f) > .6):
            n += 1; out.append(f"{(pay, d, a)} ee {ee[j]:.2f} {e:.2f} er {er[j]:.2f} {f} esa {esa[j]:.3f} {w:.3f} cost {base[j]:.2f}")
    raise AssertionError(f"SUMMARY {year}: {n} of {len(R)} differ | " + " | ".join(out[:8]))


def test_family():
    out = []
    for y in (2022, 2023, 2024):
        for d in (None, False, True):
            P = {"a": {"age": {y: 40}, "employment_income": {y: 30000}}, "b": {"age": {y: 38}, "employment_income": {y: 8000}}, "c": {"age": {y: 6}}, "e": {"age": {y: 3}}}
            if d is not None:
                P["a"]["is_full_year_category_a_director"] = {y: d}
            s = Simulation(situation=dict(people=P, benunits={"u": {"members": list(P), "would_claim_uc": {y: True}, "is_married": {y: True}}}, households={"h": {"members": list(P), "region": {y: "LONDON"}, "rent": {y: 15000}, "tenure_type": {y: "RENT_PRIVATELY"}}}))
            out.append((y, d, float(s.calculate("universal_credit", y)[0]), s.calculate("ni_class_1_employee", y).tolist(), s.calculate("ni_class_4_main", y).tolist(), s.calculate("income_tax", y).tolist(), float(s.calculate("household_net_income", y)[0])))
    raise AssertionError(f"SUMMARY family {out}")
