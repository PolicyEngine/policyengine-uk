"""Throwaway comparison of tax credits with the law, not for merging."""

import base64
import json
import zlib
from fractions import Fraction as F
from math import ceil, floor

import numpy as np
import pytest

from policyengine_uk import Simulation

# Typed from the regulations: basic, 30 hours, couple or lone parent,
# disability, severe disability; child, disabled child, severely disabled child
# (each the whole rate), family; lower and higher threshold; SMP weekly rate.
LAW = {
    2015: (1960, 810, 2010, 2970, 1275, 2780, 5920, 7195, 545, 6420, 16105, 13958),
    2016: (1960, 810, 2010, 2970, 1275, 2780, 5920, 7195, 545, 6420, 16105, 13958),
    2017: (1960, 810, 2010, 3000, 1290, 2780, 3175, 4465, 545, 6420, 16105, 14098),
    2018: (1960, 810, 2010, 3090, 1330, 2780, 3275, 4600, 545, 6420, 16105, 14518),
    2019: (1960, 810, 2010, 3165, 1365, 2780, 3355, 4715, 545, 6420, 16105, 14868),
    2020: (3040, 825, 2045, 3220, 1390, 2830, 3415, 4800, 545, 6530, 16385, 15120),
    2021: (2005, 830, 2060, 3240, 1400, 2845, 3435, 4825, 545, 6565, 16480, 15197),
    2022: (2070, 860, 2125, 3345, 1445, 2935, 3545, 4975, 545, 6770, 17005, 15666),
    2023: (2280, 950, 2340, 3685, 1595, 3235, 3905, 5480, 545, 7455, 18725, 17248),
    2024: (2435, 1015, 2500, 3935, 1705, 3455, 4170, 5850, 545, 7955, 19995, 18403),
}
N = {y: 366 if y in (2015, 2019, 2023) else 365 for y in LAW}
REGIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
REST = [
    "household_net_income", "housing_benefit", "pension_credit", "universal_credit",
    "council_tax_benefit", "cost_of_living_means_tested_payment", "tax_free_childcare",
    "scottish_child_payment", "child_benefit", "income_tax", "esa_income",
]


def daily(rate, y):
    return ceil(F(rate * 100, N[y])) * N[y]


def law(y, a, kids, inc, wtc_claim, ctc_claim):
    """Award in pence. a: adults (hours, disabled, severe). kids: (birth year,
    disabled, severe, charge in pence). inc: income in pence."""
    b, h30, two, dis, sev, ch, dch, sch, fam, low, high, _ = LAW[y]
    couple = len(a) == 2
    hours = [x[0] for x in a]
    work = max(hours) >= 16
    if not kids:
        ok = max(hours) >= 30 or any(x[0] >= 16 and x[1] for x in a)
    elif couple:
        ok = (work and sum(hours) >= 24) or any(x[0] >= 16 and x[1] for x in a)
    else:
        ok = work
    wtc = 0
    if ok and wtc_claim:
        wtc = daily(b, y)
        wtc += daily(two, y) * (couple or bool(kids))
        wtc += daily(h30, y) * (
            max(hours) >= 30 or (couple and bool(kids) and work and sum(hours) >= 30)
        )
        wtc += daily(dis, y) * sum(x[0] >= 16 and x[1] for x in a)
        wtc += daily(sev, y) * sum(bool(x[2]) for x in a)
        charges = [k[3] for k in kids if k[3] > 0]
        if charges and min(hours) >= 16:
            costs = ceil(F(sum(charges), 5200)) * 5200
            cap = ceil(F(30000 if len(charges) > 1 else 17500, 7)) * N[y]
            wtc += ceil(F(7, 10) * min(costs, cap))
    ctc = 0
    if kids and ctc_claim:
        if y < 2017 or any(k[0] <= 2017 for k in kids):
            ctc += daily(fam, y)
        for k in kids:
            if y < 2017:
                ctc += daily(sch if k[2] else dch if k[1] else ch, y)
            else:
                ctc += daily(ch, y)
                ctc += daily(sch, y) if k[2] else daily(dch, y) if k[1] else 0
    red = lambda t: floor(F(41, 100) * max(0, inc - t))
    w = max(0, wtc - red(low * 100))
    t = high * 100
    if wtc:
        t = max(t, low * 100 + ceil(wtc / F(41, 100)))
    c = max(0, ctc - red(t))
    if w + c < 2600:
        w = c = 0
    return w, c, wtc, ctc, t


def build(y, rng, n):
    b, h30, two, dis, sev, ch, dch, sch, fam, low, high, smp = LAW[y]
    out = []
    groups = [
        "lone", "couple", "sick", "smp", "care1", "care2", "diskid", "sevkid",
        "disworker", "single", "edge_low", "edge_high", "edge_26", "ctconly",
        "saver", "trader", "negative",
    ]
    for i in range(n):
        g = groups[i % len(groups)]
        couple = g in ("couple",) or (g not in ("lone",) and rng.random() < 0.45)
        hrs = [int(rng.choice([16, 20, 30, 37]))]
        if couple:
            hrs.append(int(rng.choice([0, 8, 14, 16, 30])))
        nk = 0 if g == "single" else int(rng.integers(1, 3))
        if g == "care2":
            nk = 2
        if g == "ctconly":
            hrs = [int(rng.choice([0, 10])) for _ in hrs]
        if g == "single":
            couple, hrs = rng.random() < 0.4, hrs[:1]
            hrs = [int(rng.choice([30, 37]))] + ([0] if couple else [])
        d = [[h, False, False] for h in hrs]
        if g == "disworker":
            d[0] = [hrs[0], True, bool(rng.random() < 0.5)]
        kids = []
        for k in range(nk):
            age = int(rng.integers(1, 15))
            kd = g in ("diskid", "sevkid") and (k == 0 or rng.random() < 0.5)
            ks = g == "sevkid" and k == 0
            charge = 0
            if g in ("care1", "care2") and (g == "care2" or k == 0):
                charge = int(rng.choice([rng.integers(1, 12_000_00), 5200_00, 520001, 9100_00, 910001, 7800_00, 15600_00]))
            kids.append((y - age, kd, ks, charge, age))
        pay = int(rng.integers(0, 45_000_00))
        if rng.random() < 0.5:
            pay = pay // 100 * 100
        f = {}
        extra = 0
        if g == "sick":
            s = int(rng.integers(100_00, 3000_00))
            f["statutory_sick_pay"], extra = s, s
        if g == "smp":
            f["statutory_maternity_pay"] = 39 * smp
            f["statutory_maternity_pay_weeks"] = 3900
            extra = 39 * (smp - 10000)
        if g == "saver":
            s = int(rng.choice([29999, 30000, 30001, 45012, 120050]))
            f["savings_interest_income"], extra = s, max(0, s - 30000)
        if g == "trader":
            s = int(rng.integers(0, 9000_00))
            loss = int(rng.integers(0, 5000_00))
            f["self_employment_income"], f["trading_loss"], extra = s, loss, s - loss
        if g == "negative":
            f["savings_interest_income"] = -50000
        cc = g != "ctconly"
        kk = [k[:4] for k in kids]
        if g.startswith("edge"):
            w0, c0, wm, cm, t = law(y, d, kk, 0, cc, True)
            if g == "edge_low":
                pay = low * 100 + int(rng.integers(-3, 4))
            elif g == "edge_high":
                pay = t + int(rng.integers(-3, 4))
            else:
                pay = t + ceil((cm - 2600) / F(41, 100)) + int(rng.integers(-6, 7))
        inc = max(0, pay + extra)
        split = int(pay * rng.random()) if couple and rng.random() < 0.7 else 0
        people = [{"age": 35, "weekly_hours": d[0][0], "employment_income": (pay - split) / 100,
                   "child_tax_credit_reported": int(bool(kids)), "working_tax_credit_reported": int(cc),
                   **{k: v / 100 for k, v in f.items()}}]
        if couple:
            people.append({"age": 36, "weekly_hours": d[1][0], "employment_income": split / 100})
        if d[0][1]:
            people[0]["is_disabled_for_benefits"] = True
        if d[0][2]:
            people[0]["is_severely_disabled_for_benefits"] = True
        for by, kd, ks, charge, age in kids:
            p = {"age": age, "date_of_birth": by * 10000 + 115}
            if charge:
                p["childcare_expenses"] = charge / 100
            if kd:
                p["is_disabled_for_benefits"] = True
            if ks:
                p["is_severely_disabled_for_benefits"] = True
            people.append(p)
        out.append((g, people, law(y, d, kk, inc, cc, True)[:2]))
    return out


def simulate(y, fams, per_home=1, **options):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (g, people, _) in enumerate(fams):
        names = [f"p{i}_{j}" for j in range(len(people))]
        for name, p in zip(names, people):
            s["people"][name] = {k: {y: v} for k, v in p.items()}
        s["benunits"][f"b{i}"] = {"members": names, "would_claim_uc": {y: False}}
        h = s["households"].setdefault(
            f"h{i // per_home}", {"members": [], "region": {y: REGIONS[(i // per_home) % 4]}}
        )
        h["members"] += names
        if (i // per_home) % 3 == 0 and per_home == 1:
            h["tenure_type"] = {y: "RENT_FROM_COUNCIL"}
            h["rent"] = {y: 6000}
            s["people"][names[0]]["housing_benefit_reported"] = {y: 1}
    return Simulation(situation=s, **options)


@pytest.mark.parametrize("per_home,seed", [(1, 31), (2, 32)])
def test_law(per_home, seed):
    rows, dump = {}, {}
    for y in LAW:
        rng = np.random.default_rng(seed * 10000 + y)
        fams = build(y, rng, 34)
        sim = simulate(y, fams, per_home)
        w = np.rint(np.asarray(sim.calculate("working_tax_credit", y), float) * 100)
        c = np.rint(np.asarray(sim.calculate("child_tax_credit", y), float) * 100)
        for i, (g, _, (lw, lc)) in enumerate(fams):
            r = rows.setdefault(g, [0, 0, 0, 0, None])
            e = int(w[i] + c[i] - lw - lc)
            r[0] += 1
            if w[i] != lw or c[i] != lc:
                r[1] += 1
                r[2] += abs(e)
                if abs(e) >= abs(r[3]):
                    r[3], r[4] = e, (y, i, int(w[i]), lw, int(c[i]), lc)
        vals = []
        for v in REST:
            try:
                x = sim.calculate(v, y, map_to="household")
                vals.append([int(z) for z in np.rint(np.asarray(x, float) * 100)])
            except Exception as err:
                vals.append(type(err).__name__)
        dump[y] = {"w": [int(x) for x in w], "c": [int(x) for x in c], "law": [list(f[2]) for f in fams], "rest": vals}
    import hashlib

    h = lambda v: hashlib.sha256(json.dumps(v).encode()).hexdigest()[:10]
    lines = [f"T{seed} {g}: n={r[0]} off={r[1]} sum={r[2]} worst={r[3]} {r[4]}" for g, r in rows.items()]
    for y, d in dump.items():
        lines.append(f"H{seed} {y} awards {h([d['w'], d['c']])} paid {sum(a + b > 0 for a, b in zip(d['w'], d['c']))} rest " + " ".join(f"{n[:8]}:{v if isinstance(v, str) else h(v)[:6]}" for n, v in zip(REST, d['rest'])))
    pytest.fail("\n".join(lines), pytrace=False)
