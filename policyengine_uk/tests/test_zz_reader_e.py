"""Throwaway comparison of tax credits with the law, not for merging."""

import base64
import hashlib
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


EXACT = [True]


def daily(rate, y):
    if not EXACT[0]:
        return F(rate * 100)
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
            if not EXACT[0]:
                week = 30000 if len(charges) > 1 else 17500
                wtc += F(7, 10) * min(sum(charges), week * 52)
                charges = []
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
    fl = floor if EXACT[0] else (lambda x: x)
    red = lambda t: fl(F(41, 100) * max(0, inc - t))
    w = max(0, wtc - red(low * 100))
    t = high * 100
    if wtc:
        t = max(t, low * 100 + (ceil(wtc / F(41, 100)) if EXACT[0] else wtc / F(41, 100)))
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
        out.append((g, people, (d, kk, inc, cc)))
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



PREV, CUR, REL = (f"tax_credits_{x}_income" for x in ("previous_year", "current_year", "relevant"))
WTC2 = "meets_working_tax_credit_criteria_for_targeted_childcare_entitlement"
CTC2 = "meets_child_tax_credit_criteria_for_targeted_childcare_entitlement"
BSF = "best_start_foods_qualifying_benefit"
SAME = [
    CUR, "tax_credits_applicable_income", "tax_credits_reduction", "tax_credits",
    "working_tax_credit", "child_tax_credit", BSF, "best_start_foods", "best_start_grant",
    WTC2, CTC2, "targeted_childcare_entitlement", "extended_childcare_entitlement",
    "tax_free_childcare", "housing_benefit", "council_tax_benefit", "pension_credit",
    "universal_credit", "cost_of_living_means_tested_payment", "scottish_child_payment",
    "winter_fuel_allowance", "pension_age_winter_heating_payment", "income_tax",
    "national_insurance", "household_benefits", "household_tax", "household_net_income",
    "benefit_cap_reduction", "free_school_meals", "child_benefit",
]
LIMIT = {2020: (16190, 7320), 2022: (17005, 7920), 2023: (18725, 8717)}


def draw(y, mode, seed, n=102):
    """Families with gifts and pensions. true net income, true last year's."""
    rng = np.random.default_rng(seed * 10000 + y)
    fams = build(y, rng, n)
    rise = 500000 if y == 2015 else 250000
    out = []
    for i, (g, people, (d, kk, inc, cc)) in enumerate(fams):
        ded = F(0)
        for p in people[: len(d)]:
            if rng.random() < 0.45:
                gift = int(rng.choice([8000, 16000, 24000, 40000, 3333, int(rng.integers(1, 90000))]))
                p["gift_aid"] = gift / 100
                ded += F(gift) / F(8, 10)
            if rng.random() < 0.45:
                pen = int(rng.integers(1, 3000_00))
                key = "personal_pension_contributions" if rng.random() < 0.4 else "employee_pension_contributions_reported"
                p[key] = pen / 100
                ded += pen
        if g == "trader" and rng.random() < 0.5:
            people[0]["age"] = 69
        if len(people) > len(d) and rng.random() < 0.3:
            people[-1]["gift_aid"] = 40.0
        net = max(F(0), inc - ded)
        step = int(rng.choice([0, rise, rise + 1, rise - 1, 250000, 250001, 249999, 600000, 1000, int(rng.integers(0, 900000))]))
        prev = floor(net) + step * (1 if rng.random() < 0.5 else -1)
        if rng.random() < 0.08:
            prev = 0
        prev = max(0, prev)
        rel = min(max(F(prev), net - rise), net + 250000)
        unit = {}
        entered = mode in ("P", "PC") and rng.random() < 0.8
        if entered:
            unit[PREV] = prev / 100
        if mode in ("NC", "PC"):
            unit[CUR] = floor(net) / 100
            net = F(floor(net))
            rel = min(max(F(prev), net - rise), net + 250000)
        out.append((g, people, (d, kk, inc, cc, net, prev, rel, entered, unit)))
    return out


def simulate2(y, fams, per_home, model):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (g, people, x) in enumerate(fams):
        names = [f"p{i}_{j}" for j in range(len(people))]
        for name, p in zip(names, people):
            s["people"][name] = {k: {y: v} for k, v in p.items()}
        unit = {k: {y: v} for k, v in x[-1].items() if k != PREV or model}
        s["benunits"][f"b{i}"] = {"members": names, "would_claim_uc": {y: False}, "would_claim_targeted_childcare": {y: True},
            "would_claim_extended_childcare": {y: i % 2 == 0}, **unit}
        h = s["households"].setdefault(f"h{i // per_home}", {"members": [], "region": {y: REGIONS[(i // per_home) % 4]}})
        h["members"] += names
        if (i // per_home) % 3 == 0:
            h["tenure_type"] = {y: "RENT_FROM_COUNCIL"}
            h["rent"] = {y: 6000}
            s["people"][names[0]]["housing_benefit_reported"] = {y: 1}
    return Simulation(situation=s)


@pytest.mark.parametrize("mode,per_home,seed", [("N", 1, 31), ("N", 2, 32), ("NC", 1, 33), ("P", 1, 34), ("P", 2, 35), ("PC", 1, 36)])
def test_draw(mode, per_home, seed):
    from policyengine_uk.system import system

    model = PREV in system.variables
    lines, dump, crit = [], {}, []
    count = dict(n=0, entered=0, off_law=0, off_annual=0, rel_wrong=0, cur_wrong=0, w2_wrong=0, bsf_wrong=0, passport=0)
    for y in LAW:
        fams = draw(y, mode, seed)
        sim = simulate2(y, fams, per_home, model)
        val = {v: np.asarray(sim.calculate(v, y)) for v in SAME if v in system.variables}
        digest = " ".join(f"{k}:{hashlib.sha256(v.tobytes()).hexdigest()[:6]}" for k, v in val.items())
        if mode in ("N", "NC"):
            lines.append(f"H{seed} {y} {hashlib.sha256(digest.encode()).hexdigest()[:16]} sums {float(val['tax_credits'].sum()):.4f} {float(val['household_net_income'].sum()):.2f} {int(val[BSF].sum())} {float(val['targeted_childcare_entitlement'].sum()):.2f}")
        rel = np.asarray(sim.calculate(REL, y), float) if model else None
        app = np.asarray(val["tax_credits_applicable_income"], float)
        w, c = (np.asarray(val[v], float) * 100 for v in ("working_tax_credit", "child_tax_credit"))
        wx, cx = (np.asarray(val[v]) for v in ("working_tax_credit", "child_tax_credit"))
        d1 = []
        for i, (g, people, (d, kk, inc, cc, net, prev, r, entered, unit)) in enumerate(fams):
            count["n"] += 1
            count["entered"] += entered
            passport = app[i] == 0 and net + prev > 0 and r > 0 and people[0]["age"] == 69
            count["passport"] += passport
            use = r if mode in ("P", "PC") else r
            if not entered:
                use = F(unit.get(CUR) and round(unit[CUR] * 100) or 0) if CUR in unit else F(inc)
                if mode in ("N", "NC"):
                    use = r
            EXACT[0] = True
            a = law(y, d, kk, 0 if passport else floor(use), cc, True)
            EXACT[0] = False
            b = law(y, d, kk, 0 if passport else use, cc, True)
            tot = w[i] + c[i]
            e1, e2 = round(tot) - a[0] - a[1], tot - float(b[0] + b[1])
            d1.append(int(e1))
            if mode in ("P", "PC"):
                count["off_law"] += abs(e1) > 0
                if abs(e2) > 1:
                    count["off_annual"] += 1
                    if model and count["off_annual"] < 6:
                        lines.append(f"X{seed} {y} {i} {g} ent={entered} tot={tot:.1f} annual={float(b[0]+b[1]):.1f} law={a[0]+a[1]} rel={rel[i]} use={float(use)/100}")
            if rel is not None and mode in ("P", "PC") and abs(rel[i] - float(use) / 100) > 0.011:
                count["rel_wrong"] += 1
                if count["rel_wrong"] < 5:
                    lines.append(f"R{seed} {y} {i} {g} rel={rel[i]} hand={float(use)/100} net={float(net)/100} prev={prev/100} cur={val[CUR][i]}")
            if mode in ("P", "PC") and entered and not passport:
                want = wx[i] > 0 and use <= 1619000
                count["w2_wrong"] += bool(val[WTC2][i]) != want
                if (i // per_home) % 3 and y in LIMIT and val["pension_credit"][i] == 0:
                    lim = LIMIT[y][1 if wx[i] > 0 else 0] * 100
                    wb = cx[i] > 0 and use <= lim
                    bad = bool(val[BSF][i]) != bool(wb)
                    count["bsf_wrong"] += bad
                    if bad and count["bsf_wrong"] < 4:
                        lines.append(f"B{seed} {y} {i} use={float(use)/100} w={wx[i]} c={cx[i]} bsf={val[BSF][i]}")
        dump[y] = d1
        if mode in ("P", "PC"):
            hh = {v: np.asarray(sim.calculate(v, y, map_to="household"), float) for v in ("household_net_income", "housing_benefit", "pension_credit", "cost_of_living_means_tested_payment", "targeted_childcare_entitlement", "extended_childcare_entitlement", "tax_free_childcare", "best_start_foods", "scottish_child_payment", "winter_fuel_allowance", "income_tax", "council_tax_benefit")}
            lines.append(f"S{seed} {y} " + " ".join(f"{k[:9]}={v.sum():.2f}" for k, v in hh.items()))
    text = base64.b64encode(zlib.compress(json.dumps(dump, separators=(",", ":")).encode(), 9)).decode()
    lines.insert(0, f"C{seed} {mode} homes_of={per_home} {count}")
    if mode in ("P", "PC"):
        lines += [f"Z{seed} {k // 380:03d} {text[k:k + 380]}" for k in range(0, len(text), 380)]
    pytest.fail("\n".join(lines), pytrace=False)
