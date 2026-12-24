"""Independent price of one English taxpayer, in exact fractions of a pound."""

from fractions import Fraction as Fr

Y = {
    2025: dict(PA=12570, B=37700, DA=500, r=Fr("0.0875"), h=Fr("0.3375")),
    2026: dict(PA=12570, B=37700, DA=500, r=Fr("0.1075"), h=Fr("0.3575")),
    2019: dict(PA=12500, B=37500, DA=2000, r=Fr("0.075"), h=Fr("0.325")),
}


def f(y, x, s, d, DA, total_left):
    B = y["B"]
    psa = 500 if total_left > B else 1000
    L = 5000
    t = Fr("0.2") * min(x, B) + Fr("0.4") * max(0, x - B)
    top = x + s
    start = max(x, min(top, max(x, L) + psa))
    t += Fr("0.2") * max(0, min(top, B) - min(start, B)) + Fr("0.4") * max(
        0, max(top, B) - max(start, B)
    )
    a = top + min(d, DA)
    b = top + d
    t += y["r"] * max(0, min(b, B) - min(a, B)) + y["h"] * max(0, max(b, B) - max(a, B))
    return t, psa


def meets(y, x, s, d, psa, most):
    B = y["B"]
    if x > B:
        return False
    if x + s > B and x + s > max(x, 5000) + psa:
        return False
    if d > most and x + s + d > B:
        return False
    if d > y["DA"] and x + s + d > B:
        return False
    return True


def solve(year, pay, sav, div, M=252, cut=0):
    y = Y[year]
    pay, sav, div = (Fr(str(v)) for v in (pay, sav, div))
    PA = y["PA"] - cut
    T = max(0, pay + sav + div - PA)
    B = y["B"]
    psa = 500 if T > B else 1000

    def search(DA, most):
        xs = [0, pay, B, 5000, B - psa]
        ws = [T - div, T, 5000 + psa, B, T - DA, B - DA]
        ds = [0, sav, psa]
        P = (
            [(x, w) for x in xs for w in ws]
            + [(x, x + e) for x in xs for e in ds]
            + [(w - e, w) for w in ws for e in ds]
        )
        out = []
        for x, w in P:
            x = min(max(x, 0, T - sav - div), pay, T)
            w = min(max(w, x, T - div), x + sav, T)
            s = w - x
            d = T - w
            t, p = f(y, x, s, d, DA, T)
            ok = meets(y, x, s, d, p, most)
            out.append((t - (M if ok else 0), d, ok))
        return out

    H = search(0, 0)
    if T <= B:
        ba = True
    else:
        w = [a for a, d, ok in H if d == 0]
        o = [a for a, d, ok in H if d > 0]
        ba = bool(w) and (not o or min(w) < min(o))
    R = search(y["DA"], y["DA"] if ba else 0)
    best = min(a for a, _, _ in R)
    got = any(ok for a, _, ok in R if a == best)
    return ba, float(max(0, best)), got


import random
import numpy as np
from policyengine_uk import Simulation


def build(year, rows, cut):
    P, B, H = {}, {}, {}
    for i, (a, b, c) in enumerate(rows):
        P[f"r{i}"] = {
            "age": {year: 40},
            "employment_income": {year: a},
            "savings_interest_income": {year: b},
            "dividend_income": {year: c},
        }
        if cut:
            P[f"r{i}"]["marriage_allowance_relinquished"] = {year: 1260}
        P[f"p{i}"] = {"age": {year: 40}}
        B[f"b{i}"] = {"members": [f"r{i}", f"p{i}"], "is_married": {year: True}}
        H[f"h{i}"] = {"members": [f"r{i}", f"p{i}"], "region": {year: "LONDON"}}
    return Simulation(situation=dict(people=P, benunits=B, households=H))


def rows(year, n, seed, cut):
    r = random.Random(seed)
    out = []
    PA = (1257000 if year != 2019 else 1250000) - (126000 if cut else 0)
    BL = 3770000 if year != 2019 else 3750000
    DA = 50000 if year != 2019 else 200000
    while len(out) < n:
        kind = r.choice("abcdef")
        s = r.choice([r.randrange(1, 60000), r.randrange(1, 1200000), 1, 50000, 50001])
        d = r.choice([r.randrange(1, 60000), r.randrange(1, 500000), 1, DA, DA + 1])
        j = r.choice([-1, 0, 1])
        if kind == "a":
            tot = BL + j
        elif kind == "b":
            tot = BL + min(s, 50000) + j
        elif kind == "c":
            tot = BL + 50000 + j
        elif kind == "d":
            tot = BL + DA + j
        elif kind == "e":
            tot = BL + 50000 + DA + j
        else:
            tot = BL + r.randrange(0, 60000 + DA)
        pay = tot + PA - s - d
        if pay > 0:
            out.append((pay / 100, s / 100, d / 100))
    return out


def test_diff():
    out = []

    def pr(*a):
        out.append(' '.join(map(str, a)))

    for year in (2019, 2025, 2026):
        for cut in (False, True):
            R = rows(year, 1500, year + cut, cut)
            sim = build(year, R, cut)
            m = sim.calculate("meets_marriage_allowance_income_conditions", year)[0::2]
            t = sim.calculate("income_tax", year).astype(float)[0::2]
            M = 0 if cut else (250 if year == 2019 else 252)
            nb = nt = nm = 0
            for c, mm, tt in zip(R, m, t):
                ba, e, got = solve(
                    year, *c, M=M, cut=(1250 if year == 2019 else 1260) if cut else 0
                )
                if cut and year == 2019:
                    continue
                if mm != got:
                    nm += 1
                    pr(year, cut, c, "meets", mm, "law", got) if nm <= 5 else None
                if abs(tt - e) > 0.006:
                    nt += 1
                    pr(
                        year, cut, c, "tax", round(tt, 3), "law", round(e, 3)
                    ) if nt <= 5 else None
            pr("SUMMARY", year, cut, len(R), "meets differ", nm, "tax differ", nt)
    raise AssertionError('\n'.join(out))
