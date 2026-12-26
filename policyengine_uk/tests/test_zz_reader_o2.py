import hashlib
from itertools import permutations
from math import ceil, floor
from random import Random

import numpy as np
import pytest
from policyengine_uk import Simulation

P = "low_earners_pension_payment"
W, C, R, D, I, G = "employment_income", "employee_pension_contributions", "personal_pension_contributions", "dividend_income", "savings_interest_income", "gift_aid"
U, E = "unused_pension_annual_allowance", "employer_pension_contributions"
OFF = {"gov.hmrc.pensions.low_earners_pension_payment.in_effect": {"2015-01-01.2035-12-31": False}}
NAT = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
KNOWN = {2024: (2306, 13991, 31092, 62430, 125140), 2025: (2827, 14921, 31092, 62430, 125140), 2026: (3967, 16956, 31092, 62430, 125140)}


def build(homes, year, **k):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, h in enumerate(homes):
        every = []
        for f, fam in enumerate(h["fams"]):
            m = [f"p{i}_{f}_{j}" for j in range(len(fam))]
            for n, p in zip(m, fam):
                s["people"][n] = {a: {year: v} for a, v in p.items()}
            every += m
            s["benunits"][f"b{i}_{f}"] = {"members": m, "is_married": {year: sum(p["age"] > 18 for p in fam) == 2}}
        s["households"][f"h{i}"] = {"members": every, **{a: {year: v} for a, v in h["house"].items()}}
    return Simulation(situation=s, **k)


def stack(bands, lo, hi):
    """tax, and whether any is at a band with flag True"""
    t, start, high = 0.0, 0.0, False
    for top, rate, flag in bands:
        x = max(0.0, min(hi, top) - max(lo, start))
        t += x * rate
        high |= flag and x > 0.004
        start = max(start, top)
    return t, high


def once(year, nation, scot_limits, ns0, sav0, div0, pa, up, ga, excess, order):
    n, s, d = order
    total = n + s + d
    brl, hrl, big = 37_700, 125_140, 1e12
    scot = nation == "SCOTLAND"
    test = scot_limits[1] if scot else brl
    raised = ga + (up if n > test + ga else 0)
    b, h = brl + raised, hrl + raised
    uk = [(b, 0.2, False), (h, 0.4, True), (big, 0.45, True)]
    if scot:
        q = scot_limits
        sc = [(q[0], 0.19, False), (q[1] + raised, 0.2, False), (q[2] + raised, 0.21, False), (q[3] + raised, 0.42, True), (q[4] + raised, 0.45, True), (big, 0.48, True)]
        aa = [(q[1] + raised, 0.2, False)] + sc[2:]
    else:
        sc = aa = uk
    t, high = stack(sc, 0, n)
    sa = 0 if total > h else 500 if total > b else 1000
    nil = min(s, max(0, 5_000 - n) + sa)
    e = 0.04 if year >= 2027 else 0.0
    x, f = stack([(b, 0.2 + e, False), (h, 0.4 + e, True), (big, 0.45 + e, True)], n + nil, n + s)
    t += x; high |= f
    r = (0.1075, 0.3575, 0.3935) if year >= 2026 else (0.0875, 0.3375, 0.3935)
    x, f = stack([(b, r[0], False), (h, r[1], True), (big, r[2], True)], n + s + min(d, 500), n + s + d)
    t += x; high |= f
    charge = stack(aa, total, total + excess)[0] if excess > 0 else 0.0
    return t, charge, high, n > test + ga


def splits(year, nation, q, ns, sav, div, pa, ga, up):
    """Income left after the allowance, over the ways of setting it that can matter (ITA 2007 s. 25(2), (3A))"""
    pa = min(pa, ns + sav + div)
    base = min(ns, pa)
    if year >= 2027:
        ons = {base}
    else:
        targets = {0.0, ns}
        for lim in (37_700, 125_140, *q):
            for z in (0, ga, ga + up):
                targets |= {lim + z, lim + z + 0.01}
        targets |= {5_000.0 - sav + z for z in (0, 500, 1_000)} | {5_000.0}
        ons = {ns - z for z in targets} | {base, pa - sav, pa - div, pa - sav - div, pa - sav + 500, pa - sav + 1_000}
    for x in ons:
        if not (max(0, pa - sav - div) - 1e-9 <= x <= base + 1e-9):
            continue
        rest = pa - x
        for y in {min(sav, rest), rest - min(div, rest), sav - 500, sav - 1_000, rest - div + 500}:
            if max(0, rest - div) - 1e-9 <= y <= min(sav, rest) + 1e-9:
                yield ns - x, sav - y, div - (rest - y)


def tax(year, nation, q, w, sav, div, net, ras, gift, excess, cut=0, credit=0, off=0, extra=0, pa=None):
    """Income tax with the annual allowance charge after the Marriage Allowance credit"""
    ns = w - net
    ani = ns + sav + div - ras - gift - off
    if pa is None:
        pa = max(0, ceil(12_570 - max(0, ani - 100_000) / 2 - 1e-6)) - cut
    best = None
    for order in splits(year, nation, q, ns, sav, div, pa, gift, ras + extra):
        # RAS is tested alone; the assumed contribution (extra) is only used when that test is met with it left out
        t, charge, high, over = once(year, nation, q, ns, sav, div, pa, ras, gift, excess, order)
        if extra:
            t, charge, high, _ = once(year, nation, q, ns, sav, div, pa, ras + extra, gift, excess, order) if over else (t, charge, high, over)
        got = max(0, t - (0 if high else credit)) + charge
        if best is None or got < best[0] - 1e-9:
            best = (got, high, pa, over)
    return best


def law(year, nation, q, p, cut, credit, cb):
    w, c, ras, d, s = (float(p.get(k, 0)) for k in (W, C, R, D, I))
    gift = float(p.get(G, 0)) * 1.25
    if c <= 0 or year < 2024:
        return 0.0
    excess = max(0.0, float(p[C]) + ras + p.get(E, 0) - 60_000 - p.get(U, 0))
    c = min(c, w)
    a = (year, nation, q, w, s, d)

    def hicbc(net):
        ani = w - net + s + d - ras - gift
        return floor(min(100, max(0, floor((ani - 60_000) / 200 + 1e-9))) / 100 * floor(cb + 1e-3) + 1e-6) if cb else 0

    after = tax(*a, c, ras, gift, excess, cut, credit)
    if cut and tax(*a, 0, ras, gift, excess, cut)[1]:
        cut = 0  # no election without the relief (ITA 2007 s. 55C(1)(c), (ca))
    before = tax(*a, 0, ras, gift, excess, cut, credit)
    saved = before[0] - after[0] + hicbc(0) - hicbc(c)
    hyp = 0.2 * c
    if nation in ("LONDON", "NORTHERN_IRELAND"):
        x = tax(*a, 0, ras, gift, excess, cut, credit, off=c)
        y = tax(*a, 0, ras, gift, excess, cut, credit, off=c, extra=c, pa=x[2])
        hyp += max(0, x[0] - y[0])
    return max(0.0, hyp - max(0.0, saved))


def draw(r):
    w = r.choice([r.randint(0, 14_000), r.randint(12_000, 20_000), r.randint(20_000, 60_000), r.randint(48_000, 75_000), r.randint(75_000, 150_000), 12_570, 50_270, 100_000])
    c = r.choice([0, 0.01, 1, 600, w, w, round(r.random() * w, 2), round(r.random() * w, 2), round(w * r.choice([0.03, 0.05, 0.08]), 2), max(0, w - 12_570), max(0, w - 50_270)])
    c = min(c, w)
    p = {"age": r.randint(20, 64), W: w, C: c}
    if r.random() < 0.3:
        p[R] = round(min(w - c, r.choice([100, 2_880, r.randint(1, 20_000)])), 2)
    if r.random() < 0.3:
        p[I] = r.choice([500, 1_000, r.randint(1, 8_000), r.randint(1, 40_000)])
    if r.random() < 0.3:
        p[D] = r.choice([500, r.randint(1, 9_000), r.randint(1, 60_000)])
    if r.random() < 0.2:
        p[G] = r.choice([100, r.randint(1, 5_000), r.randint(1, 30_000)])
    if r.random() < 0.25:
        p[E] = r.choice([r.randint(1, 10_000), r.randint(10_000, 80_000)])
    if r.random() < 0.3:
        p[U] = r.choice([20_000, 200_000])
    return p


def people(year):
    r = Random(year * 31 + 3372)
    homes = []
    n = 0
    while n < 260:
        house = {"region": r.choice(NAT)}
        k = r.random()
        if k < 0.3:
            low = draw(r)
            low[W] = r.randint(0, 13_500)
            low[C] = round(r.choice([0, 0.05, 0.5, 1]) * low[W], 2)
            for z in (R, D, I, G, E):
                low.pop(z, None)
            homes.append(dict(fams=[[{**low, "would_claim_marriage_allowance": True}, {**draw(r), "would_claim_marriage_allowance": True}]], house=house))
            n += 2
        elif k < 0.4:
            homes.append(dict(fams=[[draw(r)] + [{"age": 4}] * r.choice([1, 2])], house=house))
            n += 1
        else:
            homes.append(dict(fams=[[draw(r)]], house=house))
            n += 1
    return homes


def h(*arrays):
    m = hashlib.sha256()
    for a in arrays:
        m.update(np.asarray(a).tobytes())
    return m.hexdigest()[:10]


@pytest.mark.parametrize("year", range(2023, 2031))
def test_people(year):
    homes = people(year)
    sim = build(homes, year)
    have = P in sim.tax_benefit_system.variables
    pay = np.asarray(sim.calculate(P, year)) if have else np.zeros(9_999)
    hni = sim.calculate("household_net_income", year)
    off = build(homes, year, reform=OFF) if have else sim
    o = {v: off.calculate(v, year) for v in ("household_net_income", "income_tax", "national_insurance", "universal_credit", "pension_credit", "tax_credits", "council_tax_benefit", "child_benefit", "hbai_household_net_income", "gov_spending")}
    out = [f"{year} main-equal hash {h(*o.values())} tax hash {h(o['income_tax'])}"]
    if not have:
        pytest.fail("\n".join(out), pytrace=False)
    sc = sim.tax_benefit_system.parameters(f"{year}-06-01").gov.hmrc.income_tax.rates.scotland.rates
    q = [float(x) for x in sc.thresholds if x > 0][:5]
    if year in KNOWN:
        assert np.allclose(q, KNOWN[year]), q
        assert np.allclose(sc.rates, (0.19, 0.2, 0.21, 0.42, 0.45, 0.48))
    cut = sim.calculate("marriage_allowance_relinquished", year)
    ma = sim.calculate("marriage_allowance", year)
    cbs = sim.calculate("child_benefit", year)
    tei = np.asarray(sim.calculate("taxable_employment_income", year), dtype=float)
    fine = 0
    gap = 0.0
    i = b = n = net = paid = wrong = worse = couples = 0
    zero_hh, rows = [], []
    for hh, home in enumerate(homes):
        fam = home["fams"][0]
        nation = home["house"]["region"]
        s = 0
        for p in fam:
            if p["age"] > 18:
                n += 1
                elected = cut[i : i + 1][0]
                gap = max(gap, abs(tei[i] - p[W]))
                l = law(year, nation, q, {**p, W: tei[i]}, float(elected), 0.2 * float(ma[i]), float(cbs[b]))
                net += p[C] > 0
                paid += pay[i] > 0
                couples += elected > 0
                fine += abs(l - pay[i]) > 0.03
                if abs(l - pay[i]) > 0.3:
                    wrong += 1
                    bad = abs(l - pay[i]) > l + 0.3
                    worse += bad
                    rows.append((not bad, f"{'WORSE ' if bad else ''}{nation[:4]} law {l:.2f} model {pay[i]:.2f} cut {elected:.0f} ma {ma[i]:.0f} " + " ".join(f"{k[:12]}={v}" for k, v in p.items() if k not in ("age", "would_claim_marriage_allowance") and v)))
            s += pay[i]
            i += 1
        b += 1
        rise = hni[hh] - o["household_net_income"][hh]
        if abs(rise - s) > 0.02 or (s == 0 and hni[hh] != o["household_net_income"][hh]):
            rows.append((False, f"NET INCOME {hh} rise {rise} pay {s}"))
    out.append(f"pay hash {h(np.round(pay, 2))}; adults {n} net pay {net} paid {paid} max {pay.max():.2f} electing {couples}; off by over 0.03: {fine}, over 0.30: {wrong}; wage gap {gap:.2f}; further than main: {worse}; scot {[round(x, 2) for x in q]}")
    out += [x for _, x in sorted(rows)[:5]]
    pytest.fail("\n".join(out), pytrace=False)
