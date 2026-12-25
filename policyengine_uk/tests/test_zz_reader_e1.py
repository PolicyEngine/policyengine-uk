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


def test_income_support_twins():
    out = []
    for year in RATES:
        r = random.Random(year)
        on, twin, none, info = [], [], [], []
        for h in range(80):
            region = ("LONDON", "SCOTLAND", "WALES", "NORTH_EAST")[h % 4]
            fams = ([], [], [])
            for f in range(r.choice([1, 2])):
                n = r.choice([1, 2])
                rows = ([], [], [])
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
                    info.append((amount, held, child))
                    rows[0].append({**base, **(facts(p) if use else {})})
                    rows[1].append({**base, "esa_contrib_reported": max(amount, 0.01) if held else 0})
                    rows[2].append(base)
                unit = {"would_claim_uc": False}
                for k in range(3):
                    fams[k].append((rows[k], unit))
            for k, target in enumerate((on, twin, none)):
                target.append((region, fams[k], {}))
        sims = [build(year, x) for x in (on, twin, none)]
        got = lambda name: [np.asarray(s.calculate(name, year)).astype(float) for s in sims]
        award = got("esa_contrib")[0]
        want = np.array([i[0] for i in info])
        held = np.array([i[1] for i in info])
        off = int((abs(award - want) > 0.02).sum())
        e, m, own = got("income_support_eligible"), got("income_support"), got("has_own_esa_award")
        tax, net = got("income_tax"), got("esa")
        out.append(
            f"T {year} people={len(info)} held={held.sum()} nil={(held & (want == 0)).sum()} award_off={off} | IS eligible on/twin/none={[int(x.sum()) for x in e]} "
            f"differ on-twin={int((e[0] != e[1]).sum())} IS amount off={int((abs(m[0] - m[1]) > 0.05).sum())} own_award differ={int((own[0] != own[1]).sum())} tax off={int((abs(tax[0] - tax[1]) > 0.05).sum())}"
        )
    pytest.fail("\n".join(out), pytrace=False)


def test_income_support_named_homes():
    y = 2025
    nil = facts({"s": 0, "w": 1, "a": 0, "ok": True, "pension": 270})
    bad = {**nil, A + "conditions_met": False}
    c = {"age": 40, "income_support_reported": 100, "is_carer_for_benefits": True}
    q = {"age": 40}
    cases = [
        ("single claimant nil", [{**c, **nil}]), ("conditions not met", [{**c, **bad}]),
        ("partner nil", [c, {**q, **nil}]), ("claimant nil, partner none", [{**c, **nil}, q]),
        ("both report IS, one nil", [{**c, **nil}, c]), ("both report IS, both nil", [{**c, **nil}, {**c, **nil}]),
        ("grown child nil", [c, {"age": 18, "is_in_full_time_education": True, **nil}]),
        ("partner reported ESA", [c, {**q, "esa_contrib_reported": 3000}]),
    ]
    sim = build(y, [("LONDON", [(p, {"would_claim_uc": False})], {}) for _, p in cases])
    e = sim.calculate("income_support_eligible", y).tolist()
    a = sim.calculate("income_support", y).tolist()
    pytest.fail("\n".join(f"T {n}: {x} {z:.2f}" for (n, _), x, z in zip(cases, e, a)), pytrace=False)


def test_student():
    out = []
    for y in (2016, 2025):
        base = {"age": 22, "current_education": "TERTIARY", "is_in_full_time_education": True}
        award = lambda **k: facts({"s": 0, "w": 0, "a": 0, "ok": True, "pension": 0, **k})
        cases = [
            ("PIP only", {}), ("PIP + reported", {"esa_contrib_reported": 4_000}), ("PIP + 25 weeks", award(w=25)),
            ("PIP + 26 weeks", award(w=26)), ("PIP + 52 support", award(s=52)), ("PIP + 52 nil", award(s=52, pension=400)),
            ("PIP + 52 assessment", award(a=52)), ("PIP + disabled flag", {"is_disabled_for_benefits": True}),
            ("PIP + reported + WRA entered", {"esa_contrib_reported": 4_000, "uc_limited_capability_for_WRA": True}),
            ("no PIP + 52 weeks", {**award(w=52), "pip_dl_category": "NONE"}),
        ]
        sim = build(y, [("LONDON", [([{**base, "pip_dl_category": "STANDARD", "is_disabled_for_benefits": False, **p}], {})], {}) for _, p in cases])
        x = sim.calculate("uc_is_excepted_from_education_condition", y).tolist()
        u = sim.calculate("universal_credit", y).tolist()
        d = sim.calculate("is_disabled_for_benefits", y).tolist()
        out += [f"T {y} {n}: excepted={a} UC={b:.2f} flag={f}" for (n, _), a, b, f in zip(cases, x, u, d)]
    pytest.fail("\n".join(out), pytrace=False)


def test_cap_claim():
    """Half a year in the support group near the cap: how far from a count by weeks."""
    out = []
    for y in (2017, 2023, 2025, 2026):
        grid = [
            (region, kids, rent, couple, k)
            for region in ("LONDON", "NORTH_EAST", "SCOTLAND") for kids in (0, 1, 2, 3, 4, 5) for rent in (8_000, 14_000, 20_000)
            for couple in (False, True) for k in (26, 27, 30)
        ]
        main, _, sup, _ = RATES[y]

        def net(maker):
            homes = []
            for region, kids, rent, couple, k in grid:
                people = [{"age": 40, "is_disabled_for_benefits": False, **maker(k)}] + ([{"age": 40}] if couple else []) + [{"age": 6}] * kids
                homes.append((region, [(people, {"would_claim_uc": True})], {"rent": rent, "tenure_type": "RENT_FROM_COUNCIL", "council_tax": 0}))
            return np.asarray(build(y, homes).calculate("household_net_income", y)).astype(float)

        f = lambda k: facts({"s": k, "w": 0, "a": 0, "ok": True, "pension": 0})
        on, full, none = net(f), net(lambda k: f(52)), net(lambda k: {})
        rep = net(lambda k: {"esa_contrib_reported": k * (main + sup)})
        share = np.array([g[-1] for g in grid]) / 52
        truth = share * full + (1 - share) * none
        a, b = on - truth, rep - truth
        worse = np.maximum(abs(a) - abs(b), 0)
        i, j = int(np.argmax(a)), int(np.argmax(worse))
        out.append(f"T {y} n={len(grid)} worse than reported in {(worse > 1).sum()} | most too much {a[i]:.0f} (reported {b[i]:.0f}) {grid[i]} | most worsened {a[j]:.0f} v {b[j]:.0f} {grid[j]} | mean abs {abs(a).mean():.0f} v {abs(b).mean():.0f} | min {a.min():.0f}")
    pytest.fail("\n".join(out), pytrace=False)
