"""Reader's own households: prints, asserts nothing."""

import hashlib
import random as rnd
import textwrap
import traceback
from fractions import Fraction as Fr

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import *

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
HI, MID, LOW = 11460, 7670, 3030  # pence a week, 2026-27
Y = 2026


def show(lines):
    out = []
    for line in lines:
        out += textwrap.wrap(line, 340) or [""]
    print("\n".join("DIAG " + o for o in out))
    pytest.fail("printed above", pytrace=False)


def up(x):
    """Nearest whole number, a half up."""
    return int((Fr(x) * 2 + 1) // 2)


def cash(rate, months):
    return up(Fr(rate * 52 * months, 12)) / 100


def child(age, cat="NONE", amount=0.0, **more):
    return dict(age=age, dla_sc_category=cat, dla_sc=amount, **more)


def build(homes, year=Y):
    """homes: list of (people list, benunit dict, household dict)."""
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (people, unit, home) in enumerate(homes):
        ids = []
        for j, p in enumerate(people):
            s["people"][f"p{i}_{j}"] = {k: {year: v} for k, v in p.items()}
            ids.append(f"p{i}_{j}")
        s["benunits"][f"b{i}"] = {
            "members": ids, **{k: {year: v} for k, v in unit.items()}
        }
        s["households"][f"h{i}"] = {
            "members": ids, "region": {year: "LONDON"},
            **{k: {year: v} for k, v in home.items()},
        }
    return s


def run(homes, names, year=Y, **kw):
    sim = Simulation(situation=build(homes, year), **kw)
    return [np.asarray(sim.calculate(n, year, map_to="benunit" if n in ("household_net_income",) else None), float) for n in names]


def table(labels, homes, names, year=Y, **kw):
    try:
        cols = run(homes, names, year, **kw)
    except Exception as e:  # noqa
        fr = [f"{f.filename.split('/')[-1]}:{f.lineno}" for f in traceback.extract_tb(e.__traceback__)][-4:]
        return [f"{labels[0]} STOP {type(e).__name__} {str(e)[:150]} {fr}"]
    return [f"{l} | " + " ".join(f"{n}={c[i]:.4f}" for n, c in zip(names, cols)) for i, l in enumerate(labels)]


BASIC = ["universal_credit", "universal_credit_pre_benefit_cap", "uc_income_reduction", "uc_maximum_amount"]


STD = {2016: (31782, 49889, 27708, 23167, 12611, 36792), 2018: (31782, 49889, 27708, 23167, 12611, 38386), 2019: (31782, 49889, 27708, 23167, 12611, 39208), 2020: (40989, 59404, 28125, 23583, 12825, 40029), 2021: (32484, 50991, 28250, 23708, 12889, 40241), 2022: (33491, 52572, 29000, 24458, 13289, 41488), 2023: (36874, 57882, 31500, 26958, 14631, 45689), 2024: (39345, 61760, 33333, 28792, 15611, 48758), 2025: (40014, 62810, 33900, 29281, 15876, 49587), 2026: (42490, 66697, 30394, 30394, 16479, 51471)}


def law(year, couple, kids, income, debt, tariff=0, capital_out=False, taper=None, care=0):
    """Pence, from regs 22, 24, 36 and Sch 6. kids: (tier, high, low months)."""
    s1, s2, first, other, low, high = STD[year]
    base = (s2 if couple else s1) + sum(first if n == 0 else other for n in range(len(kids)))
    total = 0
    for m in range(12):
        top = base + (8667 if year == 2021 and m < 6 else 0) + care
        for h, l in kids:
            top += high if m < h else low if m < h + l else 0
        award = max(0, top - up(Fr(income, 12)) - tariff - (taper or 0))
        demand = up(Fr(debt) * (base * 0 + (s2 if couple else s1) + (8667 if year == 2021 and m < 6 else 0)))
        total += award - min(demand, max(0, award - 1))
    return 0 if capital_out else total


def worker(rng, partial):
    pay = rng.choice([0, 3000, 9000, 12570, 18000, 24000.37, 31234.56, 40000])
    p = dict(age=rng.randint(25, 62), employment_income=float(pay), self_employment_income=float(rng.choice([0, 0, 0, 2500, 9000.55])), private_pension_income=float(rng.choice([0, 0, 1200.5, 5000])), pension_contributions=float(rng.choice([0, 0, 900.33])), employment_expenses=float(rng.choice([0, 0, 155.5])), payroll_giving=float(rng.choice([0, 0, 120])))
    q = {**p, "age": rng.randint(25, 62), "employment_income": float(rng.choice([0, 8000, 15000.01])), "self_employment_income": float(rng.choice([0, 0, 4000]))}
    people = [p] + ([q] if rng.random() < 0.4 else [])
    kids = rng.choice([0, 1, 2]) if not partial else rng.choice([1, 2])
    for i in range(kids):
        cat = rng.choice(["HIGHER", "MIDDLE"]) if partial and i == 0 else rng.choice(["NONE", "HIGHER"])
        m = rng.randint(1, 11) if partial and i == 0 else 12
        people.append(child(rng.randint(2, 12), cat, 0.0 if cat == "NONE" else round({"HIGHER": 1, "MIDDLE": .66928}[cat] * 0 + (114.60 if cat == "HIGHER" else 76.70) * 52 * m / 12, 2), childcare_expenses=float(rng.choice([0, 0, 3000.5, 9000]))))
    if rng.random() < 0.2 and not partial:
        people.append(dict(age=16, months_since_last_birthday=7, current_education="NOT_IN_EDUCATION"))
    debt = rng.choice([0, 0, .15])
    return people, dict(uc_has_deduction=debt > 0, uc_deduction_rate=debt), dict(region=rng.choice(["LONDON", "WALES", "NORTHERN_IRELAND"] + ([] if partial else ["SCOTLAND"])), savings=float(rng.choice([0, 7000])), tenure_type=rng.choice(["RENT_PRIVATELY", "OWNED_OUTRIGHT"]), rent=0.0)



def pence(x):
    return int(round(float(x) * 100))


def test_apart():
    """Families without entitlement, students, leavers, Scottish bills."""
    lines = []
    for year, w, lo in ((2016, 82.30, 55.10), (2021, 89.60, 60.00), (2023, 101.75, 68.10), (2026, 114.60, 76.70)):
        sets, labels, want = [], [], []
        s1, s2, f, o, el, eh = STD[year]
        for cat, rate, add in (("HIGHER", w, eh), ("MIDDLE", lo, el)):
            for m in (1, 2, 6, 11):
                for sav in (15999.99, 16000.0, 16000.01, 17000.0):
                    sets.append(([dict(age=40), child(9, cat, round(rate * 52 * m / 12, 2))], {}, {"savings": sav}))
                    first = 30394 if year == 2026 else f
                    tops = [s1 + first + (8667 if year == 2021 and i < 6 else 0) + (add if i < m else 0) for i in range(12)]
                    want.append(0 if sav > 16000 else sum(t - 17400 for t in tops))
                    labels.append(f"{cat[0]}{m}/{sav}")
        uc = run(sets, ["universal_credit"], year)[0]
        bad = [f"{l}:{pence(g)}~{x}" for l, g, x in zip(labels, uc, want) if pence(g) != x]
        lines.append(f"A {year} n={len(sets)} zero-right={sum(pence(g) == 0 for g, x in zip(uc, want) if x == 0)}/{want.count(0)} all-right={len(sets) - len(bad)} bad {bad[:12]}")
    six = cash(HI, 6)
    H = [([dict(age=40, employment_income=6000.0), child(9, "HIGHER", six)], {}, {"savings": 17000.0}),
         ([dict(age=40), child(9, "HIGHER", six), child(5, "HIGHER", six)], {}, {"savings": 17000.0}),
         ([dict(age=40), child(9, "MIDDLE", cash(MID, 6))], {}, {"savings": 50000.0}),
         ([dict(age=70), child(9, "HIGHER", six)], {}, {"savings": 0.0}),
         ([dict(age=70), dict(age=70), child(9, "MIDDLE", cash(MID, 6))], {}, {"savings": 0.0}),
         ([dict(age=70), dict(age=55), child(9, "HIGHER", six)], {}, {"savings": 0.0}),
         ([dict(age=40), child(9, "HIGHER", six)], {"would_claim_uc": False}, {"savings": 0.0})]
    lines += table(["B pay6000 sav17000", "B two kids sav17000", "B mid sav50000", "B age70", "B 70,70", "B mixed-age 70,55 want 14739.18", "B no claim"], H, BASIC)
    lines += table(["B eligible False"], [([dict(age=40), child(9, "HIGHER", six)], {"is_uc_eligible": False}, {})], BASIC[:2])
    sc = ["universal_credit", "scottish_child_payment", "winter_heating_payment", "household_net_income"]
    C = lambda a, sav, m: ([dict(age=a), dict(age=9, cdp_care_category="HIGHER", cdp_care=cash(HI, m))], {}, {"region": "SCOTLAND", "savings": sav})
    for l, h in (("scot 17000 6m", C(40, 17000.0, 6)), ("scot 17000 2m", C(40, 17000.0, 2)), ("scot 16000.01 6m", C(40, 16000.01, 6)), ("scot 16000 6m", C(40, 16000.0, 6)), ("scot age70 6m", C(70, 0.0, 6))):
        sim = Simulation(situation=build([h]))
        lines.append(f"B {l} " + " ".join(f"{n}={np.asarray(sim.calculate(n, Y)).sum():.2f}" for n in sc))
    # Students in 2021-22 and 2026-27.
    st = dict(current_education="TERTIARY", is_in_full_time_education=True)
    leaver = lambda **k: dict(age=16, months_since_last_birthday=7, current_education="NOT_IN_EDUCATION", **k)
    for year, rate in ((2021, 89.60), (2026, 114.60)):
        half = round(rate * 26, 2)
        d = dict(dla_sc_category="HIGHER", dla_sc=half)
        H, L = [], []
        for pen in (0.0, 3000.0, 6000.0):
            for loan in (0.0, 4000.0):
                for dd, t in (({"dla_sc_category": "NONE", "dla_sc": 0.0}, "no"), (d, "own6m")):
                    H.append(([dict(age=40, private_pension_income=pen, student_loan_counted_for_benefits=loan, uc_student_income_assessment_periods=9, **st), leaver(**dd)], {}, {}))
                    L.append(f"{int(pen)}/{int(loan)}/{t}")
        uc, pre, red, mx = run(H, BASIC, year)
        lines.append(f"S {year} leaver-only student " + " ".join(f"{l}={pence(a)}" for l, a in zip(L, uc)))
        H, L = [], []
        for pen in (0.0, 6000.0):
            for loan in (0.0, 4000.0):
                H.append(([dict(age=40, private_pension_income=pen, student_loan_counted_for_benefits=loan, uc_student_income_assessment_periods=9, **st), leaver(), child(9, "HIGHER", half)], {}, {}))
                L.append(f"{int(pen)}/{int(loan)}")
        uc, pre, red, mx = run(H, BASIC, year)
        lines.append(f"S {year} student leaver+young6m " + " ".join(f"{l}={pence(a)}" for l, a in zip(L, uc)))
    # A leaver beside a younger child with an award for part of the year.
    rng = rnd.Random(99)
    H, want, notes = [], [], []
    for _ in range(150):
        m = rng.randint(1, 11)
        cat = rng.choice(["HIGHER", "MIDDLE"])
        add = 51471 if cat == "HIGHER" else 16479
        pen = rng.randint(0, 180000)
        debt = rng.choice([0, 0, .05, .15])
        tot = 0
        for i in range(12):
            a = max(0, 42490 + 30394 + (35188 if i < 5 else 0) + (add if i < m else 0) - pen)
            tot += a - min(up(Fr(str(debt)) * 42490), max(0, a - 1))
        H.append(([dict(age=50, private_pension_income=pen * 12 / 100), leaver(), child(9, cat, cash(HI if cat == "HIGHER" else MID, m))], dict(uc_has_deduction=debt > 0, uc_deduction_rate=debt), {}))
        want.append(tot)
        notes.append(f"{cat}{m} pen={pen} debt={debt}")
    uc = run(H, ["universal_credit"])[0]
    gap = [pence(g) - x for g, x in zip(uc, want)]
    lines.append(f"L leavers n=150 exact={gap.count(0)} over6p={sum(abs(x) > 6 for x in gap)} sumabs={sum(map(abs, gap))} worst " + str(sorted(((abs(x), x, n) for x, n in zip(gap, notes)), reverse=True)[:4]))
    show(lines)


def scot(pay, pen, m, high=True, tax=3000.0, kids=1, **unit):
    k = [dict(age=9 - i, cdp_care_category=("HIGHER" if high else "MIDDLE") if i == 0 and m else "NONE", cdp_care=cash(HI if high else MID, m) if i == 0 and m else 0.0) for i in range(kids)]
    return ([dict(age=40, employment_income=float(pay), private_pension_income=float(pen), council_tax_benefit_reported=100.0)] + k, dict(claims_all_entitled_benefits=True, would_claim_uc=True, **unit), {"region": "SCOTLAND", "council_tax": tax, "savings": 0.0})


def test_scottish_bills():
    names = ["universal_credit", "council_tax_reduction_relevant_universal_credit_payments", "council_tax_reduction_working_age_applicable_income", "council_tax_reduction_working_age_applicable_amount", "simulated_council_tax_reduction_benunit", "uc_earned_income", "uc_unearned_income", "uc_child_element", "household_net_income"]
    rng = rnd.Random(57)
    homes, tag = [], []
    for pay, pen, m in ((16800, 0, 6), (19200, 0, 6), (24000, 0, 6), (30000, 0, 6), (24000, 0, 2), (24000, 0, 11), (0, 7200, 6), (16800, 0, 0), (16800, 0, 12), (18000, 3000, 9)):
        homes.append(scot(pay, pen, m))
        tag.append(f"{pay}/{pen}/H{m}")
    homes.append(scot(24000, 0, 6, high=False))
    tag.append("24000/0/M6")
    homes.append(scot(24000, 0, 6, kids=2))
    tag.append("24000/0/H6 two kids")
    named = len(homes)
    for _ in range(300):
        m, high, kids = rng.randint(1, 11), rng.random() < 0.6, rng.choice([1, 2])
        pay, pen = rng.choice([0, 9000, 14000, 18000, 22000, 26000, 30000, 34000]), rng.choice([0, 0, 2400, 6000])
        homes.append(scot(pay, pen, m, high, rng.choice([1200.0, 2000.0, 3000.0]), kids))
        tag.append(f"{pay}/{pen}/{'H' if high else 'M'}{m}/{kids}k")
    cols = run(homes, names)
    lines, ctrerr, relerr = [], [], []
    for i, (h, t) in enumerate(zip(homes, tag)):
        uc, rel, inc, amt, ctr, earn, un, ce, net = (c[i] for c in cols)
        kid = h[0][1]
        m = round(kid["cdp_care"] / (52 * (114.60 if kid["cdp_care_category"] == "HIGHER" else 76.70)) * 12) if kid["cdp_care"] else 0
        add = 51471 if kid["cdp_care_category"] == "HIGHER" else 16479
        base = 30394 * (len(h[0]) - 1)
        take = up(Fr(str(round(earn, 2))) * 55 / 12) + up(Fr(str(round(un, 2))) * 100 / 12)
        law = 0
        for j in range(12):
            x = add if j < m else 0
            law += min(base + x, max(0, 42490 + base + x - take))
        law /= 100
        tax = h[2]["council_tax"]
        right = min(tax, max(0, tax - 0.2 * max(0, inc - rel + law - amt)))
        relerr.append(rel - law)
        ctrerr.append(ctr - right)
        if i < named:
            lines.append(f"T {t} uc={uc:.2f} relevant={rel:.2f} law={law:.2f} income={inc:.2f} amount={amt:.2f} ctr={ctr:.2f} right={right:.2f} net={net:.2f}")
    e = np.array(ctrerr[named:])
    lines.append(f"T random n={len(e)} ctr exact={int((np.abs(e) < .03).sum())} over={int((e > .03).sum())} under={int((e < -.03).sum())} max {e.max():.2f} min {e.min():.2f} sumabs {np.abs(e).sum():.2f} worst {tag[named + int(np.argmax(np.abs(e)))]}")
    lines.append("TE " + ",".join(f"{x * 100:.0f}" for x in e))
    lines.append("TR " + ",".join(f"{x * 100:.0f}" for x in relerr[named:]))
    show(lines)


def test_gap():
    """How far the year's award lies from the sum of the months, no reform."""
    rng = rnd.Random(7)
    lines = []
    for year in (2018, 2021, 2023, 2026, 2027, 2028, 2029):
        homes = [worker(rng, True) for _ in range(150)]
        for h in homes:
            if h[2]["tenure_type"] == "RENT_PRIVATELY":
                h[2]["rent"] = rng.randint(0, 1500000) / 100
            for p in h[0]:
                if "dla_sc" in p and rng.random() < .5:
                    p["childcare_expenses"] = rng.randint(0, 1500000) / 100
        try:
            uc, pre, red, mx, tfc, cap = run(homes, BASIC + ["forgoes_universal_credit_for_tax_free_childcare", "uc_benefit_cap_reduction_after_floor"], year)
        except Exception as e:  # noqa
            lines.append(f"G {year} STOP {type(e).__name__} {str(e)[:200]}")
            continue
        gap = np.where(tfc > 0, 0, pre - (mx - red))
        lines.append(f"G {year} gap min {gap.min():.4f} max {gap.max():.4f} at {int(np.argmax(np.abs(gap)))} n>.06 {int((np.abs(gap) > .06).sum())} uc {uc.sum():.2f} sha {hashlib.sha1(np.round(uc, 2).tobytes()).hexdigest()[:6]}")
    show(lines)


def test_kinds():
    lines = []
    six = cash(HI, 6)

    def one(label, homes, names=("universal_credit",), year=Y, **kw):
        try:
            sim = Simulation(situation=build(homes, year), **kw)
            lines.append(f"K {label} " + " ".join(f"{n}={[round(float(x), 4) for x in np.asarray(sim.calculate(n, year))]}" for n in names))
        except Exception as e:  # noqa
            fr = [f"{f.filename.split('/')[-1]}:{f.lineno}" for f in traceback.extract_tb(e.__traceback__)][-3:]
            lines.append(f"K {label} STOP {type(e).__name__} {str(e)[:160]} {fr}")

    base = ([dict(age=40, private_pension_income=10800.0), child(9, "HIGHER", six)], {}, {})
    one("mtr earner 18000", [([dict(age=40, employment_income=18000.0), child(9, "HIGHER", six)], {}, {})], ("universal_credit", "marginal_tax_rate", "cliff_gap"))
    one("mtr earner 30000 two families", [([dict(age=40, employment_income=30000.0), child(9, "HIGHER", six)], {}, {}), base], ("universal_credit", "marginal_tax_rate"))
    one("trace", [base], trace=True)
    for a, cat, amt, t in ((16, "ENHANCED", 114.60, "pip enh"), (17, "STANDARD", 76.70, "pip std")):
        one(f"{t} age{a} in education 6m pen1100", [([dict(age=45, private_pension_income=13200.0), dict(age=a, current_education="UPPER_SECONDARY", pip_dl_category=cat, pip_dl=round(amt * 26, 2))], {}, {})])
    one("mobility only LOWER 6m pen 800", [([dict(age=45, private_pension_income=9600.0), child(9, dla_m_category="LOWER", dla_m=round(30.30 * 26, 2))], {}, {})])
    one("adp enh 17 scot 6m", [([dict(age=45, private_pension_income=13200.0), dict(age=17, current_education="UPPER_SECONDARY", adp_daily_living_category="ENHANCED", adp_daily_living=six)], {}, {"region": "SCOTLAND"})])
    one("dla high 3m + pip std 3m age16", [([dict(age=45, private_pension_income=12000.0), dict(age=16, current_education="UPPER_SECONDARY", dla_sc_category="HIGHER", dla_sc=cash(HI, 3), pip_dl_category="STANDARD", pip_dl=cash(MID, 3))], {}, {})])
    one("parent 20 pen 800", [([dict(age=20, private_pension_income=9600.0), child(2, "HIGHER", six)], {}, {})])
    one("parent 17 alone", [([dict(age=17), child(1, "HIGHER", six)], {}, {})])
    one("trade loss", [([dict(age=40, self_employment_income=-5000.0, employment_income=15000.0), child(9, "HIGHER", six)], {}, {})])
    one("child with income 4000", [([dict(age=40, private_pension_income=10800.0), child(9, "HIGHER", six, employment_income=4000.0)], {}, {})])
    one("grown child 20 disabled", [([dict(age=45, private_pension_income=10800.0), child(20, "HIGHER", six), child(9)], {}, {})])
    one("carer", [([dict(age=40, care_hours=40.0, private_pension_income=12000.0), child(9, "HIGHER", six)], {}, {})], ("universal_credit", "uc_carer_element", "carers_allowance"))
    one("lcwra", [([dict(age=40, private_pension_income=14400.0, uc_limited_capability_for_WRA=True), child(9, "HIGHER", six)], {}, {})], ("universal_credit", "uc_LCWRA_element"))
    one("claims as single", [([dict(age=40, private_pension_income=9600.0), dict(age=40), child(9, "HIGHER", six)], {"uc_member_of_couple_claims_as_single_person": True}, {})])
    one("grace cap rent 24000 none award", [([dict(age=40), child(9, "HIGHER", six)], {"uc_benefit_cap_grace_period_months": 9}, {"tenure_type": "RENT_PRIVATELY", "rent": 24000.0})], ("universal_credit", "uc_benefit_cap_reduction"))
    one("entered both additions", [([dict(age=40, private_pension_income=9000.0), dict(age=9, uc_individual_severely_disabled_child_element=1029.42)], {}, {})])
    one("entered pre cap", [([dict(age=40, private_pension_income=9000.0), child(9, "HIGHER", six)], {"universal_credit_pre_benefit_cap": 500.0}, {})])
    one("legacy reports 2024", [([dict(age=40, employment_income=12000.0, child_tax_credit_reported=3000.0), child(9, "HIGHER", round(108.55 * 26, 2))], {}, {})], ("universal_credit", "child_tax_credit"), 2024)
    for r in ("WALES",):
        one("wales ctr", [([dict(age=40, employment_income=22000.0, council_tax_benefit_reported=100.0), child(9, "HIGHER", six)], {"claims_all_entitled_benefits": True}, {"region": r, "council_tax": 1800.0})], ("universal_credit", "council_tax_reduction"))
    one("england ctr", [([dict(age=40, employment_income=22000.0, council_tax_benefit_reported=100.0), child(9, "HIGHER", six)], {"claims_all_entitled_benefits": True}, {"region": "NORTH_EAST", "council_tax": 1800.0})], ("universal_credit", "council_tax_reduction"))
    # Two years in one simulation, and a change after a calculation.
    try:
        s = build([base])
        s["people"]["p0_1"]["dla_sc"][2025] = 2871.70
        s["people"]["p0_1"]["dla_sc_category"][2025] = "HIGHER"
        s["people"]["p0_0"]["private_pension_income"][2025] = 10800.0
        s["people"]["p0_0"]["age"][2025] = 39
        s["people"]["p0_1"]["age"][2025] = 8
        sim = Simulation(situation=s)
        a = [float(sim.calculate("universal_credit", y)[0]) for y in (2025, 2026, 2027)]
        sim.set_input("dla_sc", 2026, np.array([0.0, 993.20]))
        lines.append(f"K two years {a}")
    except Exception as e:  # noqa
        lines.append(f"K two years STOP {str(e)[:200]}")
    s = build([base])
    s["axes"] = [[{"name": "employment_income", "min": 0, "max": 40000, "count": 9, "period": Y}]]
    try:
        sim = Simulation(situation=s)
        lines.append("K axes " + str([round(float(x), 2) for x in sim.calculate("universal_credit", Y)]))
    except Exception as e:  # noqa
        lines.append(f"K axes STOP {str(e)[:200]}")
    show(lines)


def test_more_bills():
    names = ["universal_credit", "council_tax_reduction_relevant_universal_credit_payments", "council_tax_reduction_working_age_applicable_income", "council_tax_reduction_working_age_applicable_amount", "council_tax_reduction", "uc_childcare_element", "household_net_income"]
    lines = []
    care = {2022: 92.40, 2023: 101.75, 2024: 108.55, 2025: 110.40, 2026: 114.60}
    for y, w in care.items():
        h, tag = [], []
        for pay, tax, cc, m in ((16800, 1500, 0, 6), (19200, 1500, 0, 6), (19200, 1500, 2400, 6), (14400, 1500, 0, 3), (19200, 1500, 0, 12)):
            a = scot(pay, 0, 0, tax=float(tax))
            a[0][1].update(cdp_care_category="HIGHER", cdp_care=round(w * 52 * m / 12, 2), childcare_expenses=float(cc), age=9)
            h.append(a)
            tag.append(f"{pay}/{tax}/cc{cc}/H{m}")
        lines += table([f"Q {y} {t}" for t in tag], h, names, y)
    a = scot(19200, 0, 6, tax=1500.0)
    a[0].insert(1, dict(age=38))
    lines += table(["Q couple 19200/1500/H6"], [a], names)
    for region in ("WALES", "NORTH_EAST", "SCOTLAND"):
        h, tag = [], []
        for prof in (3600.0, 9000.0):
            for m in (0, 3, 6):
                c = dict(age=7, dla_sc_category="HIGHER" if m else "NONE", dla_sc=round(89.60 * 52 * m / 12, 2))
                h.append(([dict(age=40, self_employment_income=prof, private_pension_income=3600.0, uc_is_in_gainful_self_employment=True, council_tax_benefit_reported=100.0), c], {"claims_all_entitled_benefits": True}, {"region": region, "council_tax": 1500.0, "savings": 0.0}))
                tag.append(f"{int(prof)}/H{m}")
        lines += table([f"W 2021 {region} {t}" for t in tag], h, ["universal_credit", "council_tax_reduction", "council_tax_reduction_uc_award_only_in_suspended_months"], 2021)
    show(lines)


def repaired():
    from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
        element_adjustment,
        spread_over_awards,
    )
    from policyengine_uk.variables.gov.dwp.universal_credit.deductions._reduction_allocation import (
        uc_reductions_by_period,
    )

    name = "council_tax_reduction_relevant_universal_credit_payments"

    def formula(benunit, period, parameters):
        elements = add(benunit, period, ["uc_child_element", "uc_childcare_element", "uc_individual_disabled_child_element", "uc_individual_severely_disabled_child_element"])
        award = benunit("council_tax_reduction_working_age_universal_credit_award", period)
        counted = min_(elements, award)
        by_period = uc_reductions_by_period(benunit, period, parameters, apply_grace=False)
        if by_period is not None:
            known, awards, _, cap = by_period
            payments = spread_over_awards(benunit, period, award, awards - cap)
            change = element_adjustment(benunit, period, parameters)
            monthly = (elements + (0 if change is None else change)) / 12
            counted = where(known & (payments.sum(axis=0) > 0), min_(monthly, payments).sum(axis=0), counted)
        return where(benunit("uc_child_element", period) > 0, counted, 0)

    V = type(name, (Variable,), dict(value_type=float, entity=BenUnit, definition_period=YEAR, label="repaired", formula=formula))

    class R(Reform):
        def apply(self):
            self.update_variable(V)

    return R


def test_repaired_bills():
    names = ["universal_credit", "council_tax_reduction_relevant_universal_credit_payments", "council_tax_reduction_working_age_applicable_income", "council_tax_reduction_working_age_applicable_amount", "simulated_council_tax_reduction_benunit", "uc_earned_income", "uc_unearned_income", "uc_child_element", "household_net_income"]
    rng = rnd.Random(57)
    homes, tag = [], []
    for pay, pen, m in ((16800, 0, 6), (19200, 0, 6), (24000, 0, 6), (30000, 0, 6), (24000, 0, 2), (24000, 0, 11), (0, 7200, 6), (16800, 0, 0), (16800, 0, 12), (18000, 3000, 9)):
        homes.append(scot(pay, pen, m))
        tag.append(f"{pay}/{pen}/H{m}")
    homes.append(scot(24000, 0, 6, high=False))
    tag.append("24000/0/M6")
    homes.append(scot(24000, 0, 6, kids=2))
    tag.append("24000/0/H6 two kids")
    named = len(homes)
    for _ in range(300):
        m, high, kids = rng.randint(1, 11), rng.random() < 0.6, rng.choice([1, 2])
        pay, pen = rng.choice([0, 9000, 14000, 18000, 22000, 26000, 30000, 34000]), rng.choice([0, 0, 2400, 6000])
        homes.append(scot(pay, pen, m, high, rng.choice([1200.0, 2000.0, 3000.0]), kids))
        tag.append(f"{pay}/{pen}/{'H' if high else 'M'}{m}/{kids}k")
    cols = run(homes, names, reform=repaired())
    lines, ctrerr, relerr = [], [], []
    for i, (h, t) in enumerate(zip(homes, tag)):
        uc, rel, inc, amt, ctr, earn, un, ce, net = (c[i] for c in cols)
        kid = h[0][1]
        m = round(kid["cdp_care"] / (52 * (114.60 if kid["cdp_care_category"] == "HIGHER" else 76.70)) * 12) if kid["cdp_care"] else 0
        add = 51471 if kid["cdp_care_category"] == "HIGHER" else 16479
        base = 30394 * (len(h[0]) - 1)
        take = up(Fr(str(round(earn, 2))) * 55 / 12) + up(Fr(str(round(un, 2))) * 100 / 12)
        law = 0
        for j in range(12):
            x = add if j < m else 0
            law += min(base + x, max(0, 42490 + base + x - take))
        law /= 100
        tax = h[2]["council_tax"]
        right = min(tax, max(0, tax - 0.2 * max(0, inc - rel + law - amt)))
        relerr.append(rel - law)
        ctrerr.append(ctr - right)
        if i < named:
            lines.append(f"T {t} uc={uc:.2f} relevant={rel:.2f} law={law:.2f} income={inc:.2f} amount={amt:.2f} ctr={ctr:.2f} right={right:.2f} net={net:.2f}")
    e = np.array(ctrerr[named:])
    lines.append(f"T random n={len(e)} ctr exact={int((np.abs(e) < .03).sum())} over={int((e > .03).sum())} under={int((e < -.03).sum())} max {e.max():.2f} min {e.min():.2f} sumabs {np.abs(e).sum():.2f} worst {tag[named + int(np.argmax(np.abs(e)))]}")
    lines.append("TE " + ",".join(f"{x * 100:.0f}" for x in e))
    lines.append("TR " + ",".join(f"{x * 100:.0f}" for x in relerr[named:]))
    show(lines)


