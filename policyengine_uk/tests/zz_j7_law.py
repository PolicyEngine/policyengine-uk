"""Throwaway: the statutory sum and the draws, standard library only. Not for merging."""

import random
from fractions import Fraction as F
from math import ceil, floor

# Typed from the regulations: basic, 30 hours, couple or lone parent; child,
# family; lower and higher threshold.
LAW = {
    2015: (1960, 810, 2010, 2780, 545, 6420, 16105),
    2016: (1960, 810, 2010, 2780, 545, 6420, 16105),
    2017: (1960, 810, 2010, 2780, 545, 6420, 16105),
    2018: (1960, 810, 2010, 2780, 545, 6420, 16105),
    2019: (1960, 810, 2010, 2780, 545, 6420, 16105),
    2020: (3040, 825, 2045, 2830, 545, 6530, 16385),
    2021: (2005, 830, 2060, 2845, 545, 6565, 16480),
    2022: (2070, 860, 2125, 2935, 545, 6770, 17005),
    2023: (2280, 950, 2340, 3235, 545, 7455, 18725),
    2024: (2435, 1015, 2500, 3455, 545, 7955, 19995),
}
N = {y: 366 if y in (2015, 2019, 2023) else 365 for y in LAW}
REGIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_WEST"]
# HMRC, finalised awards 2017-18, supplement on payments, table 6, all awards,
# thousands: rows this year's income band, columns last year's.
BANDS = [0, 5, 10, 15, 20, 30, 40, 50, 60]
MOVES = [
    [662, 99, 24, 8, 4, 1, 0, 0],
    [183, 757, 104, 23, 10, 2, 1, 0],
    [51, 181, 465, 66, 23, 4, 1, 1],
    [18, 40, 141, 284, 60, 6, 1, 1],
    [8, 16, 44, 138, 429, 36, 4, 2],
    [1, 2, 4, 10, 92, 128, 6, 1],
    [0, 0, 0, 1, 4, 20, 16, 1],
    [0, 0, 0, 0, 0, 1, 2, 3],
]


def daily(rate, y):
    return ceil(F(rate * 100, N[y])) * N[y]


def award(y, hours, births, charge, inc, weekly=None):
    """(WTC, CTC) in pence. charge: list of pence a year for each child."""
    basic, thirty, two, child, fam, low, high = LAW[y]
    kids, couple = len(births), len(hours) == 2
    top = max(hours)
    if not kids:
        ok = top >= 30
    elif couple:
        ok = top >= 16 and sum(hours) >= 24
    else:
        ok = top >= 16
    w = 0
    if ok:
        w = daily(basic, y) + daily(two, y) * (couple or kids > 0)
        w += daily(thirty, y) * (top >= 30 or (couple and kids > 0 and sum(hours) >= 30))
        paid = [x for x in charge if x > 0]
        if paid and min(hours) >= 16:
            a_week = weekly if weekly is not None else F(sum(paid), 52)
            costs = ceil(a_week / 100) * 5200
            cap = ceil(F(30000 if len(paid) > 1 else 17500, 7)) * N[y]
            w += ceil(F(7, 10) * min(costs, cap))
    c = 0
    if kids:
        old = sorted(b for b in births)
        if y < 2017 or any(b < 20170406 for b in births):
            c += daily(fam, y)
        n = 0
        for b in old:
            if b < 20170406 or n < 2:
                c += daily(child, y)
            n += 1
    red = lambda t: floor(F(41, 100) * max(0, floor(inc) - t))
    W = max(0, w - red(low * 100))
    t = high * 100
    if w:
        t = max(t, low * 100 + ceil(w / F(41, 100)))
    C = max(0, c - red(t))
    return (0, 0) if W + C < 2600 else (W, C)


def relevant(y, cur, prev):
    return min(max(prev, cur - (500000 if y == 2015 else 250000), 0), cur + 250000)


def band_income(r, b):
    return int(r.uniform(BANDS[b], BANDS[b + 1]) * 1000) * 100


def draw(y, n, seed):
    r = random.Random(seed * 10000 + y)
    cells = [(i, j) for i in range(8) for j in range(8)]
    weights = [MOVES[i][j] for i, j in cells]
    out = []
    for k in range(n):
        i, j = r.choices(cells, weights)[0]
        cur = band_income(r, i)
        if i == 0 and r.random() < 0.6:
            cur = 0
        if i != j:
            prev = band_income(r, j)
        elif r.random() < 0.2 or cur == 0:
            prev = cur
        else:
            prev = int(max(0, cur * (1 - r.gauss(0.02, 0.05)))) // 100 * 100
        couple = r.random() < 0.5
        kids = r.choices([0, 1, 2, 3], [12, 35, 35, 18])[0]
        one = cur if not couple or r.random() < 0.4 else int(cur * r.uniform(0.55, 0.9)) // 100 * 100
        pays = [one] + ([cur - one] if couple else [])
        hours = [0 if p == 0 else 10 if p < 600000 else 16 if p < 1000000 else 24 if p < 1500000 else 35 for p in pays]
        births = [(y - r.randint(1, 14)) * 10000 + 115 for _ in range(kids)]
        charge = [0] * kids
        if kids and min(hours) >= 16 and r.random() < 0.45:
            for q in range(min(kids, r.choice([1, 1, 2]))):
                charge[q] = r.randint(10, 260) * 5200 if r.random() < 0.5 else r.randint(50000, 1200000)
        rent = r.randint(80, 150) * 5200 if r.random() < 0.45 else 0
        out.append(dict(y=y, cur=cur, prev=prev, pays=pays, hours=hours, births=births, charge=charge, rent=rent,
                        region=REGIONS[r.randrange(5)]))
    return out


def edge(y, n, seed):
    """Families whom only the daily rounding brings to the 26 pounds."""
    r = random.Random(seed * 10000 + y)
    out = []
    while len(out) < n:
        couple = r.random() < 0.6
        kids = r.choices([1, 2, 3], [5, 4, 1])[0]
        births = [(y - r.randint(1, 14)) * 10000 + 115 for _ in range(kids)]
        hours = [16, 16][: 1 + couple] if r.random() < 0.6 else [10, 10][: 1 + couple]
        lo, hi = 0, 9000000
        while lo < hi:
            m = (lo + hi + 1) // 2
            if sum(award(y, hours, births, [0] * kids, m)):
                lo = m
            else:
                hi = m - 1
        cur = lo - r.randint(0, 300)
        x = r.random()
        prev = cur if x < 0.2 else int(cur * (1 - r.gauss(0.03, 0.08)))
        one = cur if not couple else cur * r.randint(50, 65) // 100
        pays = [one] + ([cur - one] if couple else [])
        charge = [0] * kids
        if r.random() < 0.5:
            charge[0] = r.randint(1000, 10000) * 100
            if hours[0] == 16:
                charge[0] = 0
        out.append(dict(y=y, cur=cur, prev=prev, pays=pays, hours=hours, births=births, charge=charge, rent=0,
                        region=REGIONS[r.randrange(5)]))
    return out


def lawful(f):
    y = f["y"]
    a = award(y, f["hours"], f["births"], f["charge"], relevant(y, f["cur"], f["prev"]))
    before = [b for b in f["births"] if b // 10000 < y]
    had = bool(sum(award(y - 1, f["hours"], before, f["charge"][: len(before)], f["prev"]))) if y > 2015 else False
    return a, had


def situation(fams, entered):
    y = fams[0]["y"]
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, f in enumerate(fams):
        names = []
        for j, (pay, h) in enumerate(zip(f["pays"], f["hours"])):
            names.append(f"a{i}_{j}")
            s["people"][names[-1]] = {
                "age": {y: 36 + j}, "employment_income": {y: pay / 100}, "weekly_hours": {y: h},
                "child_tax_credit_reported": {y: int(j == 0 and bool(f["births"]))},
                "working_tax_credit_reported": {y: int(j == 0)},
                "housing_benefit_reported": {y: int(j == 0 and f["rent"] > 0)},
                "date_of_birth": {y: (y - 36 - j) * 10000 + 115}, "childcare_expenses": {y: 0},
            }
        for j, (b, c) in enumerate(zip(f["births"], f["charge"])):
            names.append(f"c{i}_{j}")
            s["people"][names[-1]] = {
                "age": {y: y - b // 10000}, "date_of_birth": {y: b}, "childcare_expenses": {y: c / 100},
                "employment_income": {y: 0}, "weekly_hours": {y: 0}, "child_tax_credit_reported": {y: 0},
                "working_tax_credit_reported": {y: 0}, "housing_benefit_reported": {y: 0},
            }
        u = {"members": names, "would_claim_uc": {y: False}}
        if entered:
            u["tax_credits_previous_year_income"] = {y: f["prev"] / 100}
            if y == 2023:
                u["cost_of_living_payment_february_2023_award"] = {y: "HAD_AWARD" if lawful(f)[1] else "HAD_NO_AWARD"}
        s["benunits"][f"b{i}"] = u
        s["households"][f"h{i}"] = {
            "members": names, "region": {y: f["region"]}, "rent": {y: f["rent"] / 100},
            "tenure_type": {y: "RENT_FROM_COUNCIL" if f["rent"] else "OWNED_OUTRIGHT"},
        }
    return s
