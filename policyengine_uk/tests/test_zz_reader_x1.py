"""Throwaway for #3598: drawn homes under the old and new files, and a hand sum of the 2015-16 law. Always fails with a table."""
import sys
from collections import Counter
from math import ceil, floor
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent / "zz_x1"))
import zz_lib as z

MONEY = ["income_tax", "CB_HITC", "personal_allowance", "child_benefit", "universal_credit", "pension_credit", "housing_benefit", "working_tax_credit", "child_tax_credit", "council_tax_benefit", "council_tax_reduction", "capital_gains_tax", "national_insurance", "student_loan_repayment", "personal_pension_contributions_tax", "household_net_income"]
FLAGS = ["is_higher_earner", "tax_band", "meets_marriage_allowance_income_conditions"]


def person(rng, year, kind, age):
    d = {"age": age}
    if kind == "child":
        if rng.random() < 0.35:
            d["dividend_income"] = z.money(rng, 0, 120_000)
        if rng.random() < 0.1:
            d["savings_interest_income"] = z.money(rng, 0, 90_000)
        return d
    d["employment_income"] = z.pick(rng, 0.0, z.money(rng, 0, 25_000), z.money(rng, 20_000, 60_000), z.money(rng, 40_000, 180_000))
    if rng.random() < 0.25:
        d["self_employment_income"] = z.pick(rng, z.money(rng, 0, 60_000), -z.money(rng, 0, 9_000))
    if rng.random() < 0.6:
        d["dividend_income"] = z.pick(rng, z.money(rng, 0, 6_000), z.money(rng, 0, 60_000), z.money(rng, 0, 200_000))
    if rng.random() < 0.4:
        d["savings_interest_income"] = z.money(rng, 0, 12_000)
    if rng.random() < 0.15:
        d["property_income"] = z.money(rng, 0, 30_000)
    if rng.random() < 0.15:
        d["gift_aid"] = z.money(rng, 0, 5_000)
    if rng.random() < 0.2:
        d[z.pick(rng, "personal_pension_contributions", "employee_pension_contributions")] = z.money(rng, 0, 8_000)
    if rng.random() < 0.08:
        d["capital_gains"] = z.money(rng, 0, 60_000)
    if age >= 66:
        d["state_pension"] = z.money(rng, 5_000, 12_000)
        d["private_pension_income"] = z.money(rng, 0, 40_000, 0.3)
    return z.clean(d)


def homes(rng, n, year):
    out = []
    for _ in range(n):
        units = []
        for u in range(1 if rng.random() < 0.8 else 2):
            old = rng.random() < 0.2
            base = int(rng.integers(66, 80)) if old else int(rng.integers(22, 60))
            ps = [person(rng, year, "adult", base)]
            couple = rng.random() < 0.6
            if couple:
                ps.append(person(rng, year, "adult", max(18, base - int(rng.integers(0, 9)))))
            if not old:
                for _c in range(int(rng.integers(0, 4))):
                    ps.append(person(rng, year, "child", int(rng.integers(0, 17))))
            at = {"is_married": bool(couple and rng.random() < 0.6), "would_claim_child_benefit": bool(rng.random() < 0.9), "child_benefit_opts_out": bool(rng.random() < 0.3), "would_claim_uc": bool(rng.random() < 0.6)}
            units.append({"people": ps, "at": at})
        home = {"region": z.pick(rng, *z.REGIONS)}
        if rng.random() < 0.4:
            home["rent"] = z.money(rng, 3_000, 15_000)
        out.append({"units": units, "at": home})
    return out


# ---- the 2015-16 law outside Scotland, by hand
def bands(x, lo, hi, limits, rates):
    """tax on the slice lo..hi"""
    t = 0.0
    edges = [0.0, *limits, float("inf")]
    for a, b, r in zip(edges, edges[1:], rates):
        t += r * max(0.0, min(hi, b) - max(lo, a))
    return t


def tax_left(x, s, v, ext):
    lim = [31_785 + ext, 150_000 + ext]
    t = bands(0, 0, x, lim, [0.2, 0.4, 0.45])
    nil = max(0.0, min(s, 5_000 - x))
    t += bands(0, x + nil, x + s, lim, [0.2, 0.4, 0.45])
    t += bands(0, x + s, x + s + v, lim, [0.0, 0.225, 0.275])
    return t


def law(N, S, D, gift, cb):
    V = D * 10 / 9
    G = gift / 0.8
    ani = N + S + V - G
    pa = max(0, ceil(round(10_600 - max(0, ani - 100_000) / 2, 7)))
    T = max(0.0, N + S + V - pa)
    L = [5_000.0, 31_785 + G, 150_000 + G]
    xs = {N - pa, N, T, T - S, T - V, T - V - S, 0.0, *L, *[l - S for l in L], *[l - T for l in L]}
    best = None
    for x in xs:
        x = min(max(x, 0.0), N)
        for s in {0.0, S, T - x, T - V - x, *[l - x for l in L]}:
            s = min(max(s, 0.0), S)
            v = T - x - s
            if v < -1e-7 or v > V + 1e-7 or (N + S + V - x - s - v) > pa + 1e-6 and T > 0:
                continue
            t = tax_left(x, s, max(0.0, v), G)
            best = t if best is None else min(best, t)
    pct = min(100, max(0, floor(round((ani - 50_000) / 100, 7)))) if ani > 50_000 else 0
    return best, pa, ani, floor(pct * floor(cb) / 100)


def law_homes(rng, n):
    out = []
    for i in range(n):
        t = int(rng.integers(6))
        d = {"age": int(rng.integers(25, 60))}
        d["employment_income"] = z.pick(rng, 0.0, z.money(rng, 0, 16_000), z.money(rng, 10_000, 50_000), z.money(rng, 40_000, 170_000))
        d["savings_interest_income"] = z.money(rng, 0, 12_000, 0.4)
        d["dividend_income"] = z.pick(rng, z.money(rng, 0, 6_000), z.money(rng, 0, 60_000), z.money(rng, 0, 220_000))
        d["gift_aid"] = z.money(rng, 0, 6_000, 0.7)
        if t == 0:  # exactly at, a penny under or over the basic rate limit
            x = 42_385 - round(d["employment_income"] % 40_000, 2)
            d["employment_income"], d["savings_interest_income"], d["gift_aid"] = round(d["employment_income"] % 40_000, 2), 0.0, 0.0
            d["dividend_income"] = round(x * 0.9 + z.pick(rng, -0.01, 0, 0.01), 2)
        out.append({"units": [{"people": [z.clean(d), {"age": 5}], "at": {"child_benefit": 1_100.0, "is_married": False}}], "at": {"region": z.pick(rng, "LONDON", "WALES", "NORTHERN_IRELAND", "SOUTH_WEST")}})
    return out


def test_table():
    jobs = {}
    for y in range(2015, 2032):
        jobs[y] = dict(homes=homes(np.random.default_rng(3598 + y), 500 if y == 2015 else 260, y), year=y, vars=MONEY + FLAGS)
    lh = law_homes(np.random.default_rng(77), 1500)
    jobs["law"] = dict(homes=lh, year=2015, vars=["income_tax", "CB_HITC", "personal_allowance", "adjusted_net_income"])
    jobs["reform"] = dict(homes=jobs[2015]["homes"][:200], year=2015, vars=["income_tax", "household_net_income"], reform={"gov.hmrc.income_tax.rates.dividend_tax_credit": {"2015-01-01.2016-04-05": 0.0}})
    old, new = z.run_all(jobs)
    lines = []
    for y in range(2015, 2032):
        hs = jobs[y]["homes"]
        ch = z.changed(hs, old[y], new[y], MONEY)
        fl = z.changed(hs, old[y], new[y], FLAGS)
        kinds = Counter()
        odd = []
        for h, c in ch.items():
            ps = [p for u in hs[h]["units"] for p in u["people"]]
            kid = any(p["age"] < 17 and (p.get("dividend_income", 0) * 1.2 + p.get("savings_interest_income", 0)) > 49_000 for p in ps)
            div = any(p.get("dividend_income") for p in ps)
            net = c.get("household_net_income")
            sign = "0" if not net else ("gain" if net[1][0] > net[0][0] else "lose")
            k = ("kid" if kid else "") + ("div" if div and y == 2015 else "") + ":" + sign
            kinds[k] += 1
            if (y > 2015 and not kid) or (y == 2015 and not div and not kid):
                odd.append((h, c, ps))
        lines.append(f"{y}: homes {len(hs)} money moves {len(ch)} {dict(kinds)} flags only {len(set(fl) - set(ch))} vars {dict(Counter(v for c in ch.values() for v in c))} ODD {len(odd)}"[:395])
        for o in odd[:3]:
            lines.append(f"   ODD {o}"[:395])
    # law
    n = new["law"]
    o = old["law"]
    bad, badold, worst = [], 0, 0
    tax, hitc, pa = (z.per_home(lh, n, v) for v in ("income_tax", "CB_HITC", "personal_allowance"))
    taxo, hitco = (z.per_home(lh, o, v) for v in ("income_tax", "CB_HITC"))
    for h, home in enumerate(lh):
        p = home["units"][0]["people"][0]
        t, a, ani, c = law(p.get("employment_income", 0), p.get("savings_interest_income", 0), p.get("dividend_income", 0), p.get("gift_aid", 0), 1100)
        if abs(tax[h][0] - t - c) > 0.03 or abs(hitc[h][0] - c) > 0.001 or abs(pa[h][0] - a) > 0.001:
            bad.append((p, "law", round(t + c, 2), a, c, "model", round(tax[h][0], 2), pa[h][0], hitc[h][0]))
        badold += abs(taxo[h][0] - t - c) > 0.03
    lines.append(f"LAW 2015-16: {len(lh)} people, new wrong {len(bad)}, old wrong {badold}")
    lines += [f"   {b}"[:395] for b in bad[:12]]
    r = z.changed(jobs["reform"]["homes"], old["reform"], new["reform"], ["income_tax", "household_net_income"])
    lines.append(f"REFORM no credit in 2015: {len(r)} of 200 differ from old")
    pytest.fail("\n".join(lines), pytrace=False)
