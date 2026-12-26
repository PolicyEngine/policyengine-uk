"""Throwaway table of drawn made-up families with tax credits. Not for merging."""
import base64
import json
import random
import zlib

N = 100
DAYS = {2022: 365, 2023: 366}
CHILD, FAMILY = {2022: 2935, 2023: 3235}, 545
BASIC, LONE, SECOND, THIRTY = {2022: 2070, 2023: 2280}, {2022: 2125, 2023: 2340}, {2022: 2125, 2023: 2340}, {2022: 860, 2023: 950}
T_W, T_C = {2022: 6770, 2023: 7455}, {2022: 17005, 2023: 18725}
up = lambda a, b: -(-a // b)


def element(rate, y):
    return up(rate * 100, DAYS[y]) * DAYS[y]


def maxima(f, y):
    """Pence: the Working and Child Tax Credit maximum of SI 2002/2005 and 2007."""
    ages = [a - (y == 2022) for a in f["kids"]]
    c = sum(element(CHILD[y], y) for _ in ages) + (element(FAMILY, y) if any(a >= 7 for a in f["kids"]) else 0)
    w = 0
    if f["hours"]:
        w = element(BASIC[y], y) + element(SECOND[y] if f["couple"] else LONE[y], y) + (element(THIRTY[y], y) if f["hours"] >= 30 else 0)
        if f["care"] and (not f["couple"] or f["hours2"] >= 16):
            cost = up(f["care"] * len(ages) * 100, 5200) * 5200
            cap = up((300 if len(ages) > 1 else 175) * 100, 7) * DAYS[y]
            w += up(70 * min(cost, cap), 100)
    return w, c


def award(f, y, income):
    """Pence a year by SI 2002/2008 regs. 7 to 9."""
    w, c = maxima(f, y)
    i = int(round(income * 100))
    cut = lambda t: max(0, (i - t) * 41 // 100)
    tc = T_C[y] * 100
    if w:
        tc = max(tc, T_W[y] * 100 + up(w * 100, 41))
    a = max(0, w - cut(T_W[y] * 100)) + max(0, c - cut(tc))
    return a if a >= 2600 else 0


def income_for(f, y, pounds):
    lo, hi = 0, 20000000
    while hi - lo > 1:
        m = (lo + hi) // 2
        w, c = maxima(f, y)
        tc = max(T_C[y] * 100, T_W[y] * 100 + up(w * 100, 41)) if w else T_C[y] * 100
        a = max(0, w - max(0, (m - T_W[y] * 100) * 41 // 100)) + max(0, c - max(0, (m - tc) * 41 // 100))
        lo, hi = (m, hi) if a > pounds * 100 else (lo, m)
    return hi / 100


clamp = lambda prev, cur: cur if prev is None else min(max(prev, cur - 2500), cur + 2500)
ENTRY = ["both, no last year", "both, last year for both", "both, last year for 2023", "both, last year for 2022", "2023 only, last year for 2023", "2023 only"]


def draw(r):
    f = {"couple": r.random() < .5, "kids": r.choice([[8], [9], [3], [4, 10], [2, 4], [11, 13]]), "hours": r.choice([0, 0, 0, 20, 35]), "hours2": r.choice([0, 20]), "care": r.choice([0, 0, r.randint(1200, 9000)]), "nation": r.choice(["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]), "entry": r.randrange(6)}
    if f["couple"] and f["hours"] and f["hours"] < 24:
        f["hours"] = 35
    near = lambda y: income_for(f, y, r.choice([r.uniform(0, 60), r.uniform(0, 60), r.uniform(20, 32), r.uniform(-1500, 1500)]))
    x22 = near(2022)
    k = r.random() if f["entry"] in (1, 3) else 0
    if k < .35:
        f["pay22"], f["last22"] = x22, (x22 + r.uniform(-1500, 1500) if k else x22)
    elif k < .7:
        f["pay22"], f["last22"] = x22 + 2500, x22 - r.uniform(0, 6000)
    else:
        f["pay22"], f["last22"] = x22 - 2500, x22 + r.uniform(0, 6000)
    f["pay22"], f["last22"] = round(max(0, f["pay22"]), 2), round(max(0, f["last22"]))
    x23 = near(2023)
    if f["entry"] in (1, 2, 4):
        x23 += 2500 if f["pay22"] <= x23 else -2500
    f["pay23"] = round(max(0, r.choice([x23, x23, x23, f["pay22"], f["pay22"] + 3000, 40000])), 2)
    return f


def fams(seed):
    r = random.Random(seed)
    return [draw(r) for _ in range(N)]


import pytest


@pytest.mark.parametrize("seed", range(1, 9))
def test_seed(seed):
    import numpy as np
    from policyengine_uk import Simulation

    pp, uu, hh = {}, {}, {}
    last = "tax_credits_previous_year_income"
    for i, f in enumerate(fams(seed)):
        e = f["entry"]
        years = (2022, 2023) if e < 4 else (2023,)
        both = lambda v: {y: v for y in years}
        names = [f"a{i}"]
        pp[f"a{i}"] = {"age": {y: 35 + y - 2023 for y in years}, "employment_income": {y: f[f"pay{y - 2000}"] for y in years}, "hours_worked": both(f["hours"] * 52), "child_tax_credit_reported": both(1), "working_tax_credit_reported": both(1 if f["hours"] else 0)}
        if f["couple"]:
            names.append(f"b{i}")
            pp[f"b{i}"] = {"age": {y: 34 + y - 2023 for y in years}, "employment_income": both(0), "hours_worked": both(f["hours2"] * 52)}
        for j, a in enumerate(f["kids"]):
            names.append(f"c{i}_{j}")
            pp[f"c{i}_{j}"] = {"age": {y: a + y - 2023 for y in years}, "childcare_expenses": both(f["care"])}
        uu[f"u{i}"] = {"members": names, "would_claim_uc": both(False), "would_claim_CTC": both(True), "would_claim_WTC": both(bool(f["hours"]))}
        if e in (1, 2, 3, 4):
            uu[f"u{i}"][last] = {**({2022: f["last22"]} if e in (1, 3) else {}), **({2023: f["pay22"]} if e in (1, 2, 4) else {})}
        hh[f"h{i}"] = {"members": names, "country": {y: f["nation"] for y in (2022, 2023)}}
    from policyengine_uk import CountryTaxBenefitSystem

    if last not in CountryTaxBenefitSystem().variables:
        for u in uu.values():
            u.pop(last, None)
    s = Simulation(situation={"people": pp, "benunits": uu, "households": hh})
    get = lambda v, y=2023: np.asarray(s.calculate(v, y, map_to="household"), np.float64).round(2)
    cols = [get("child_tax_credit") + get("working_tax_credit"), get("cost_of_living_means_tested_payment"), get("tax_free_childcare"), get("free_school_meals"), get("household_net_income"), get("child_tax_credit", 2022) + get("working_tax_credit", 2022), get("housing_benefit"), get("council_tax_benefit")]
    raw = base64.b64encode(zlib.compress(json.dumps([[round(float(x), 2) for x in c] for c in cols], separators=(",", ":")).encode(), 9)).decode()
    pytest.fail("\n".join(f"Z{seed}:{n:02d}:{raw[k:k + 330]}" for n, k in enumerate(range(0, len(raw), 330))), pytrace=False)
