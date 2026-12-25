"""Throwaway comparison table. Not for merging."""

import math
import random

import numpy as np
import pytest

from policyengine_uk import Simulation

RATES = {
    2015: (73.10, 57.90, 36.20, 29.05), 2016: (73.10, 57.90, 36.20, 29.05), 2017: (73.10, 57.90, 36.20, 0),
    2018: (73.10, 57.90, 37.65, 0), 2019: (73.10, 57.90, 38.55, 0), 2020: (74.35, 58.90, 39.20, 0),
    2021: (74.70, 59.20, 39.40, 0), 2022: (77.00, 61.05, 40.60, 0), 2023: (84.80, 67.20, 44.70, 0),
    2024: (90.50, 71.70, 47.70, 0), 2025: (92.05, 72.90, 48.50, 0), 2026: (95.55, 75.65, 50.35, 0),
}
A = "esa_contrib_assessed_"


def law(year, p):
    if not p["ok"]:
        return 0.0
    main, young, support, wrag = (round(100 * x) for x in RATES[year])
    left, total = 52, 0
    # Whole pence off, a fraction in the claimant's favour.
    cut = max(round(100 * p["pension"]) - 8500, 0) // 2
    for weeks, rate in (
        (p["s"], main + support),
        (p["w"], main + wrag),
        (p["a"], young if p["age"] < 25 else main),
    ):
        k = min(max(weeks, 0), left)
        left -= k
        total += k * max(rate - cut, 0)
    return total / 100


def weeks(p):
    return (max(p["s"], 0) + max(p["w"], 0) + max(p["a"], 0)) * p["ok"]


def facts(p):
    return {
        "esa_contrib_use_assessed_award": True, A + "conditions_met": p["ok"],
        A + "support_group_weeks": p["s"], A + "work_related_group_weeks": p["w"],
        A + "assessment_phase_weeks": p["a"], A + "weekly_pension": p["pension"],
    }


def build(year, homes):
    s = {"people": {}, "benunits": {}, "households": {}}
    for h, (region, families, home) in enumerate(homes):
        members = []
        for f, (people, unit) in enumerate(families):
            names = [f"p{h}_{f}_{i}" for i in range(len(people))]
            for n, p in zip(names, people):
                s["people"][n] = {k: {year: v} for k, v in p.items()}
            s["benunits"][f"b{h}_{f}"] = {"members": names, **{k: {year: v} for k, v in unit.items()}}
            members += names
        s["households"][f"h{h}"] = {"members": members, "region": {year: region}, **{k: {year: v} for k, v in home.items()}}
    return Simulation(situation=s)


def draw(r):
    return {
        "s": r.choice([0, 0, 1, 25, 26, 52, 60, -4]), "w": r.choice([0, 0, 1, 26, 39, 52, -4]),
        "a": r.choice([0, 0, 13, 52]), "ok": r.random() < 0.85,
        "pension": r.choice([0, 0, 85, 85.01, 85.03, 120.55, 269.1, 270, 366, 367, 900, -10]),
        "age": r.choice([17, 24, 25, 40, 58]),
    }


def test_income_support_2019():
    year = 2019
    r = random.Random(year)
    on, twin = [], []
    for h in range(80):
        region = ("LONDON", "SCOTLAND", "WALES", "NORTH_EAST")[h % 4]
        fams = ([], [])
        for f in range(r.choice([1, 2])):
            n = r.choice([1, 2])
            rows = ([], [])
            for i in range(n + r.choice([0, 1])):
                child = i >= n
                p = draw(r)
                base = {"age": r.choice([3, 5, 6, 17, 19]) if child else p["age"]}
                p["age"] = base["age"]
                use = r.random() < (0.1 if child else 0.7)
                if not child:
                    base["income_support_reported"] = r.choice([0, 100, 100])
                    base["is_carer_for_benefits"] = r.random() < 0.7
                    base["employment_income"] = r.choice([0, 0, 2_000])
                amount = law(year, p) if use else 0
                held = use and weeks(p) > 0
                rows[0].append({**base, **(facts(p) if use else {})})
                rows[1].append({**base, "esa_contrib_reported": max(amount, 0.01) if held else 0})
            for k in range(2):
                fams[k].append((rows[k], {"would_claim_uc": False}))
        on.append((region, fams[0], {}))
        twin.append((region, fams[1], {}))
    a, b = (build(year, x) for x in (on, twin))
    x, z = (np.asarray(s.calculate("income_support", year)) for s in (a, b))
    out, k = [], 0
    for h, (_, fams, _) in enumerate(on):
        for f, fam in enumerate(fams):
            if abs(x[k] - z[k]) > 0.05:
                out.append(f"T19 {x[k]} v {z[k]}: {fam[0]} twin {twin[h][1][f][0]}")
            k += 1
    pytest.fail("\n".join(out), pytrace=False)


def scan(y, grid, people_of, home_of, rest):
    """Net income with the switch, with the same award reported, and the count by weeks."""
    main, _, sup, _ = RATES[min(y, 2026)]

    def sim(maker):
        homes = []
        for g in grid:
            people = people_of(g)
            people[0] = {**people[0], **maker(g[-1])}
            homes.append((g[0], [(people, {"would_claim_uc": True})], home_of(g)))
        return build(y, homes)

    n = lambda s: np.asarray(s.calculate("household_net_income", y)).astype(float)
    f = lambda s, w: facts({"s": s, "w": w, "a": 0, "ok": True, "pension": 0})
    fill = (lambda k: 52 - k) if rest else (lambda k: 0)
    on = sim(lambda k: f(k, fill(k)))
    paid = np.asarray(on.calculate("esa_contrib", y)).astype(float)
    paid = {g: a for g, a in zip(grid, paid[paid > 0])}
    amounts = {g[-1]: paid[g] for g in grid}
    rep = sim(lambda k: {"esa_contrib_reported": amounts[k]})
    full = sim(lambda k: f(52, 0))
    none = sim((lambda k: f(0, 52)) if rest else (lambda k: {}))
    share = np.array([g[-1] for g in grid]) / 52
    truth = share * n(full) + (1 - share) * n(none)
    return n(on) - truth, n(rep) - truth, truth, on, rep, full, none


def people_of(g):
    _, kids, _, couple, pay, _ = g
    return [{"age": 40, "is_disabled_for_benefits": False}] + ([{"age": 38, "employment_income": pay}] if couple else []) + [{"age": 6}] * kids


def home_of(g):
    return {"rent": g[2], "tenure_type": "RENT_FROM_COUNCIL", "council_tax": 0}


@pytest.mark.parametrize("y", [2019, 2025, 2026, 2028])
def test_cap(y):
    grid = [
        (region, kids, rent, couple, 0, k)
        for region in ("LONDON", "NORTH_EAST", "SCOTLAND", "NORTHERN_IRELAND") for kids in (0, 1, 2, 3)
        for rent in (6_000, 9_000, 12_000, 16_000, 20_000, 26_000) for couple in (False, True) for k in (26, 27)
    ]
    out = []
    for rest in (False, True):
        a, b, truth, *_ = scan(y, grid, people_of, home_of, rest)
        gap = abs(a) - abs(b)
        far = gap > 1
        big = np.where(far, a, -1e9)
        i, j = int(np.argmax(big)), int(np.argmax(gap))
        over = [(rent, int((far & (a > 5_400) & np.array([g[2] == rent for g in grid])).sum())) for rent in (6_000, 9_000, 12_000, 16_000, 20_000, 26_000)]
        out.append(f"C {y} rest={'WRAG' if rest else 'none'} n={len(grid)} further than reported={far.sum()} of which over 5,400 too much={int((far & (a > 5400)).sum())} by rent {over}")
        out.append(f"C {y}   most too much where further: {a[i]:.0f} v {b[i]:.0f} {grid[i]} truth {truth[i]:.0f}; most added distance {gap[j]:.0f} ({a[j]:.0f} v {b[j]:.0f}) {grid[j]}")
    pytest.fail("\n".join(out), pytrace=False)


def test_cap_named():
    y, out = 2026, []
    grid = [("SCOTLAND", 2, 20_000, False, 0, 26), ("NORTH_EAST", 2, 12_000, False, 0, 26), ("LONDON", 1, 16_000, False, 0, 26), ("NORTH_EAST", 3, 9_000, False, 0, 27)]
    for rest in (False, True):
        a, b, truth, on, rep, full, none = scan(y, grid, people_of, home_of, rest)
        for i, g in enumerate(grid):
            row = []
            for label, s in (("on", on), ("rep", rep), ("full", full), ("none", none)):
                v = lambda n: float(np.asarray(s.calculate(n, y, map_to="household"))[i])
                row.append(f"{label}: net {v('household_net_income'):.0f} UC {v('universal_credit'):.0f} ESA {v('esa_contrib'):.0f} el {v('uc_LCWRA_element'):.0f} cut {v('benefit_cap_reduction'):.0f}")
            out.append(f"N {g} rest={rest} law {truth[i]:.0f} on {a[i]:+.0f} rep {b[i]:+.0f} | " + " | ".join(row))
    pytest.fail("\n".join(out), pytrace=False)
