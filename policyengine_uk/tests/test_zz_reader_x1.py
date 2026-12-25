"""Throwaway for #3593: old and new files on drawn homes, against a hand sum of the law. Always fails with a table."""
import sys
from collections import Counter
from math import ceil
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent / "zz_x1"))
import zz_lib as z

INF = float("inf")
PA = {2015: 10_600, 2016: 11_000, 2017: 11_500, 2018: 11_850, 2019: 12_500, 2020: 12_500}
LB = {2015: 31_785, 2016: 32_000, 2017: 33_500, 2018: 34_500, 2019: 37_500, 2020: 37_500}
DA = {2015: 0, 2016: 5_000, 2017: 5_000, 2018: 2_000, 2019: 2_000, 2020: 2_000, 2021: 2_000, 2022: 2_000, 2023: 1_000}
SCOT = {
    2019: ([2_049, 12_444, 30_930, 150_000], [0.19, 0.2, 0.21, 0.41, 0.46]),
    2022: ([2_162, 13_118, 31_092, 150_000], [0.19, 0.2, 0.21, 0.41, 0.46]),
    2026: ([3_967, 16_956, 31_092, 62_430, 125_140], [0.19, 0.2, 0.21, 0.42, 0.45, 0.48]),
}


def div_rates(y):
    return [0.075, 0.325, 0.381] if y < 2022 else [0.0875, 0.3375, 0.3935] if y < 2026 else [0.1075, 0.3575, 0.3935]


def slice_tax(lo, hi, limits, rates):
    t, a = 0.0, 0.0
    for b, r in zip([*limits, INF], rates):
        if hi > a and lo < b:
            t += r * (min(hi, b) - max(lo, a))
        a = b
    return t


def law(y, scot, N, S, D, P=0.0, G=0.0, net=0.0):
    """Liability less relief at source at 20%, in the share of allowances with least tax; not below nil."""
    N = max(0.0, N - net)
    ani = N + S + D - G - P
    pa = max(0, ceil(round(PA.get(y, 12_570) - max(0, ani - 100_000) / 2, 6)))
    ext = G + P
    add = 150_000 if y < 2023 else 125_140
    lim = [LB.get(y, 37_700) + ext, add + ext]
    if scot:
        ls, rs = SCOT[y]
        ls = [ls[0], *[l + ext for l in ls[1:]]]
    else:
        ls, rs = lim, [0.2, 0.4, 0.45]
    T = max(0.0, N + S + D - pa)
    psa = 0 if y < 2016 else 1_000 if T <= lim[0] else 500 if T <= lim[1] else 0
    da, dr = DA.get(y, 500), div_rates(y)
    L = [5_000.0, *lim, *ls]
    xs = {N - pa, N, T, T - S, T - D, T - D - S, 0.0, *L, *[l - S for l in L], *[5_000 - S - psa]}
    best = INF
    for x in {min(max(x, 0.0), N) for x in xs}:
        for s in {min(max(s, 0.0), S) for s in (0.0, S, T - x, T - D - x, T - x - da, psa, 5_000 - x + psa, *[l - x for l in L])}:
            v = T - x - s
            if v < -1e-7 or v > D + 1e-7:
                continue
            t = slice_tax(0, x, ls, rs)
            a = x + max(0.0, min(s, 5_000 - x)) + psa
            if x + s > a:
                t += slice_tax(a, x + s, lim, [0.2, 0.4, 0.45])
            a = x + s + da
            if x + s + v > a:
                t += slice_tax(a, x + s + v, lim, dr)
            best = min(best, t)
    if best == INF:
        best = 0.0
    return max(0.0, best - 0.2 * P)


def draw(rng, y, style):
    N = z.pick(rng, z.money(rng, 0, 14_000), z.money(rng, 11_000, 25_000), z.money(rng, 15_000, 60_000), z.money(rng, 40_000, 140_000))
    d = {"age": int(rng.integers(25, 60)), "employment_income": N}
    d["savings_interest_income"] = z.pick(rng, z.money(rng, 0, 8_000), z.money(rng, 0, 30_000), 0.0, z.money(rng, 0, 120_000))
    if style != "nodiv":
        d["dividend_income"] = z.pick(rng, z.money(rng, 0, 600), z.money(rng, 0, 9_000), z.money(rng, 0, 60_000))
    cap = max(3_600.0, N)
    P = z.pick(rng, z.money(rng, 0, cap), z.money(rng, 0, min(cap, 6_000)), round(max(0.0, N - PA.get(y, 12_570)) + z.pick(rng, 0, 0.01, -0.01, 1), 2))
    d["personal_pension_contributions"] = min(max(P, 0.0), cap)
    if rng.random() < 0.15:
        d["gift_aid"] = z.money(rng, 0, 4_000)
    if rng.random() < 0.15:
        d["employee_pension_contributions"] = round(max(0.0, min(N - d["personal_pension_contributions"], 5_000)) * float(rng.random()), 2)
    return z.clean(d)


def amounts(p):
    return [p.get(k, 0.0) for k in ("employment_income", "savings_interest_income", "dividend_income", "personal_pension_contributions")] + [p.get("gift_aid", 0.0) / 0.8, p.get("employee_pension_contributions", 0.0)]


WIDE = ["income_tax", "CB_HITC", "personal_allowance", "marriage_allowance", "universal_credit", "pension_credit", "housing_benefit", "child_tax_credit", "working_tax_credit", "council_tax_benefit", "capital_gains_tax", "household_net_income"]


def wide_homes(rng, n, y):
    out = []
    for _ in range(n):
        units = []
        for u in range(1 if rng.random() < 0.75 else 2):
            old = rng.random() < 0.3
            ps = []
            for i in range(2 if rng.random() < 0.6 else 1):
                p = draw(rng, y, "nodiv" if rng.random() < 0.6 else "")
                p["age"] = int(rng.integers(66, 80)) if old else int(rng.integers(22, 60))
                if old:
                    p["state_pension"] = z.money(rng, 5_000, 12_000)
                    p["employment_income"] = z.money(rng, 0, 9_000, 0.5)
                if rng.random() < 0.3:
                    p.pop("personal_pension_contributions", None)
                if rng.random() < 0.2:
                    p["property_income"] = z.money(rng, 0, 15_000)
                if rng.random() < 0.15:
                    p["self_employment_income"] = z.pick(rng, z.money(rng, 0, 20_000), -z.money(rng, 0, 5_000))
                ps.append(z.clean(p))
            two = len(ps) == 2
            if not old and rng.random() < 0.4:
                ps.append({"age": int(rng.integers(0, 16))})
            units.append({"people": ps, "at": {"is_married": bool(two and rng.random() < 0.7), "would_claim_uc": bool(rng.random() < 0.6)}})
        home = {"region": z.pick(rng, *z.REGIONS)}
        if rng.random() < 0.4:
            home["rent"] = z.money(rng, 3_000, 15_000)
        out.append({"units": units, "at": home})
    return out


def test_table():
    jobs, lines = {}, []
    for y in (2015, 2016, 2018, 2019, 2021, 2023, 2024, 2026):
        for style in ("nodiv", "div"):
            for reg in ("RUK", "SCO") if y in SCOT or y == 2015 else ("RUK",):
                rng = np.random.default_rng(y * 10 + len(style) + len(jobs))
                hs = [{"units": [{"people": [draw(rng, y, style)]}], "at": {"region": "SCOTLAND" if reg == "SCO" else z.pick(rng, "LONDON", "WALES", "NORTHERN_IRELAND")}} for _ in range(400)]
                if y == 2015 and reg == "SCO":
                    continue
                jobs[y, style, reg] = dict(homes=hs, year=y, vars=["income_tax", "personal_pension_contributions_tax"])
    CL = []
    for y, reg in ((2026, "SCOTLAND"), (2019, "SCOTLAND"), (2026, "LONDON")):
        for wages, interest, div, ps in ((21_570, 6_000, 0, (0, 5_000, 5_033, 5_034, 5_050, 6_950, 6_952, 7_000, 9_000)), (17_570, 6_000, 0, (0, 100, 1_000, 1_032, 1_034, 2_000, 5_000)), (20_000, 6_000, 6_000, (0, 12_000, 12_429, 12_430, 12_431, 15_000))):
            for q in ps:
                CL.append((y, reg, {"age": 40, **z.clean({"employment_income": float(wages), "savings_interest_income": float(interest), "dividend_income": float(div), "personal_pension_contributions": float(q)})}))
    for y in (2019, 2026):
        jobs[y, "cliff", ""] = dict(homes=[{"units": [{"people": [c[2]]}], "at": {"region": c[1]}} for c in CL if c[0] == y], year=y, vars=["income_tax"])
    old, new = z.run_all(jobs)
    for key, job in jobs.items():
        y, style, reg = key
        hs = job["homes"]
        if style == "cliff":
            for home, t0, t1 in zip(hs, old[key]["income_tax"][1], new[key]["income_tax"][1]):
                p = home["units"][0]["people"][0]
                sc = home["at"]["region"] == "SCOTLAND"
                lines.append(f"CLIFF {y} {home['at']['region'][:3]} {amounts(p)[:4]} law {law(y, sc, *amounts(p)):.2f} old {t0:.2f} new {t1:.2f}")
            continue
        a = [x[0] for x in z.per_home(hs, old[key], "income_tax")]
        b = [x[0] for x in z.per_home(hs, new[key], "income_tax")]
        aa = new[key]["personal_pension_contributions_tax"][1]
        a, b = np.array(a) - aa, np.array(b) - aa
        k, far, off = Counter(), [], []
        for h, home in enumerate(hs):
            p = home["units"][0]["people"][0]
            t = law(y, reg == "SCO", *amounts(p))
            eo, en = a[h] - t, b[h] - t
            k["oldok"] += abs(eo) < 0.03
            k["newok"] += abs(en) < 0.03
            if abs(eo - en) > 0.005:
                k["moved"] += 1
                k["moved to law"] += abs(en) < 0.03
                if abs(en) > abs(eo) + 0.01:
                    k["further"] += 1
                    far.append((p, "law", round(t, 2), "old", round(a[h], 2), "new", round(b[h], 2)))
            k["gap old"] += round(abs(eo))
            k["gap new"] += round(abs(en))
            k["new above law"] += en > 0.03 and abs(eo - en) > 0.005
            if abs(eo - en) <= 0.005 and abs(en) > 0.03:
                off.append((p, "law", round(t, 2), "both", round(b[h], 2)))
            if abs(eo - en) <= 0.005 and abs(en) > 0.03 and style == "nodiv":
                k["same, off law"] += 1
                k["  of these P within taxed non-savings"] += p.get("personal_pension_contributions", 0) <= amounts(p)[0] - amounts(p)[5] - PA.get(y, 12_570)
        lines.append(f"{key} n={len(hs)} { {a: int(b) for a, b in k.items()} }")
        lines += [f"   FAR {f}"[:395] for f in far[:2]]
        lines += [f"   OFF {f}"[:300] for f in off[:1]]
    pytest.fail("\n".join(lines), pytrace=False)
