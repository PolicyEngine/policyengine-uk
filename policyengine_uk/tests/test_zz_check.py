import random
from fractions import Fraction as F
import numpy as np
import pytest
from policyengine_uk import Simulation

Y = 2015


def pa(ani):
    return max(0, -((-(F(10600) - max(F(0), ani - 100000) / 2)) // 1))


def law(pay, sav, div, red, gift, pension, cb, cut=False):
    pay, sav, div, red, gift, pension = (F(str(v)) for v in (pay, sav, div, red, gift, pension))
    D = div * F(10, 9); G = gift * F(5, 4)
    ani = pay + sav + D - pension - G
    A = pa(ani) - (1060 if cut else 0) + pension
    A = max(A, F(0)); B = 31785 + G; H = 150000 + G
    T = max(F(0), pay + sav + D - A)
    M = F(212) if (T <= B and not cut) else F(0)

    def bands(lo, hi, rates):
        t = F(0)
        for a, b, r in ((F(0), B, rates[0]), (B, H, rates[1]), (H, F(10**12), rates[2])):
            t += max(F(0), min(hi, b) - max(lo, a)) * r
        return t

    def left(x, s, d):
        nil = max(F(0), min(s, 5000 - x))
        step5 = bands(F(0), x, (F(1, 5), F(2, 5), F(9, 20))) + bands(x + nil, x + s, (F(1, 5), F(2, 5), F(9, 20))) + bands(x + s, T, (F(1, 10), F(13, 40), F(3, 8)))
        return max(F(0), max(F(0), step5 - red - M) - d / 10)

    e = [F(0), F(5000), B, H, T, pay, sav, D]
    pts = sorted({p - q for p in e for q in e} | set(e) | {T - p - q for p in e for q in e})
    X = [p for p in pts if 0 <= p <= pay]; S = [p for p in pts if 0 <= p <= sav]; V = [p for p in pts if 0 <= p <= D]
    sh = {(x, s, T - x - s) for x in X for s in S if 0 <= T - x - s <= D} | {(x, T - x - d, d) for x in X for d in V if 0 <= T - x - d <= sav} | {(T - s - d, s, d) for s in S for d in V if 0 <= T - s - d <= pay}
    best = min(left(*q) for q in sh)
    pct = 0 if ani <= 50000 else min(100, (ani - 50000) // 100)
    return float(best + (cb * pct) // 100), T <= B, pa(ani) - (1060 if cut else 0)


def rows(n, seed):
    q = random.Random(seed); out = []
    while len(out) < n:
        d = q.choice([0, 1, q.randrange(1, 6000000), q.randrange(1, 6000000), q.randrange(1, 300000), 14000000])
        s = q.choice([0, 0, 0, q.randrange(1, 900000), 500000])
        g = q.choice([0, 0, 0, 80000, q.randrange(1, 90000)]); p = q.choice([0, 0, 0, q.randrange(1, 300000)])
        red = q.choice([0, 0, 5000, 30000, 200000])
        cb = q.choice([0, 0, 1076, 1100])
        # aim at a limit: basic rate, taper steps, charge steps, additional rate
        target = q.choice([4238500 + p + F(5 * g, 4), 10000000 + 200 * q.randrange(0, 10601) + p + F(5 * g, 4), 5000000 + 10000 * q.randrange(0, 101) + p + F(5 * g, 4), 15000000 + p + F(5 * g, 4), q.randrange(0, 20000000)])
        pay = int(target - s - F(10 * d, 9)) + q.choice([-1, 0, 1, 2, 50])
        if pay >= 0:
            out.append((pay / 100, s / 100, d / 100, red / 100, g / 100, p / 100, cb))
    return out


@pytest.mark.parametrize("seed,region,cut", [(1, "LONDON", False), (2, "SCOTLAND", False), (3, "WALES", False), (4, "NORTHERN_IRELAND", True)])
def test_law(seed, region, cut):
    R = rows(300, seed); P, B, H = {}, {}, {}
    for i, (pay, s, d, red, g, p, cb) in enumerate(R):
        P[f"r{i}"] = {"age": {Y: 40}, "employment_income": {Y: pay}, "savings_interest_income": {Y: s}, "dividend_income": {Y: d}, "other_tax_credits": {Y: red}, "gift_aid": {Y: g}, "personal_pension_contributions": {Y: p}}
        if cut:
            P[f"r{i}"]["marriage_allowance_relinquished"] = {Y: 1060}
        P[f"p{i}"] = {"age": {Y: 40}}; P[f"c{i}"] = {"age": {Y: 5}}
        m = [f"r{i}", f"p{i}", f"c{i}"]
        B[f"b{i}"] = {"members": m, "is_married": {Y: True}, "child_benefit": {Y: cb}}
        H[f"h{i}"] = {"members": m, "region": {Y: region}}
    sim = Simulation(situation=dict(people=P, benunits=B, households=H))
    t = sim.calculate("income_tax", Y).astype(float)[0::3]
    m = sim.calculate("meets_marriage_allowance_income_conditions", Y)[0::3]
    a = sim.calculate("personal_allowance", Y).astype(float)[0::3]
    out = []; n = 0
    for c, tt, mm, aa in zip(R, t, m, a):
        e, ok, all_ = law(*c, cut=cut)
        if abs(tt - e) > 0.02 or bool(mm) != ok or aa != max(0, all_):
            n += 1; out.append(f"{c}: tax {tt:.3f} law {e:.3f}; meets {mm} {ok}; PA {aa} {all_}")
    raise AssertionError(f"SUMMARY {region} cut={cut}: {n} of {len(R)} differ | " + " | ".join(out[:7]))


def test_pension_person():
    """State Pension is worked out or entered; a ninth of a penny under a step."""
    ppl = {}
    for i, sp in enumerate((None, 6000.0)):
        ppl[f"a{i}"] = {"age": {Y: 70}, "employment_income": {Y: 40000.19 if sp is None else 34000.19}, "dividend_income": {Y: 54001.62}}
        if sp:
            ppl[f"a{i}"]["state_pension"] = {Y: sp}
    sim = Simulation(situation=dict(people=ppl, benunits={k: {"members": [k]} for k in ppl}, households={k: {"members": [k], "region": {Y: "LONDON"}} for k in ppl}))
    raise AssertionError(f"SUMMARY pension {sim.calculate('state_pension', Y)} {sim.calculate('personal_allowance', Y)} {sim.calculate('income_tax', Y)} {sim.calculate('adjusted_net_income', Y)}")
