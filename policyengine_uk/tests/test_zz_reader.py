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


def test_eligibility():
    six = cash(HI, 6)
    homes, labels = [], []

    def add(label, people, unit=None, **home):
        labels.append(label)
        homes.append((people, unit or {}, {"savings": 0, **home}))

    P = lambda age=40, pay=0.0, pen=0.0: dict(age=age, employment_income=pay, private_pension_income=pen)
    add("E1 sav17000 6m high", [P(), child(9, "HIGHER", six)], savings=17000)
    add("E1b sav17000 full year high", [P(), child(9, "HIGHER", cash(HI, 12))], savings=17000)
    add("E1c sav17000 none", [P(), child(9)], savings=17000)
    add("E2 sav17000 1m high", [P(), child(9, "HIGHER", cash(HI, 1))], savings=17000)
    add("E3 sav17000 11m high", [P(), child(9, "HIGHER", cash(HI, 11))], savings=17000)
    add("E4 sav50000 6m mid", [P(), child(9, "MIDDLE", cash(MID, 6))], savings=50000)
    add("E5 sav17000 6m high pay6000", [P(pay=6000), child(9, "HIGHER", six)], savings=17000)
    add("E6 sav16000 6m high", [P(), child(9, "HIGHER", six)], savings=16000)
    add("E7 sav16000.01 6m high", [P(), child(9, "HIGHER", six)], savings=16000.01)
    add("E8 age70 6m high", [P(70), child(9, "HIGHER", six)])
    add("E8b age70 full year", [P(70), child(9, "HIGHER", cash(HI, 12))])
    add("E9 couple 70,70 6m mid", [P(70), P(70), child(9, "MIDDLE", cash(MID, 6))])
    add("E10 age70 pension 15000 6m high", [P(70, pen=15000), child(9, "HIGHER", six)])
    add("E11 two kids 6m high sav17000", [P(), child(9, "HIGHER", six), child(5, "HIGHER", six)], savings=17000)
    add("E12 wouldnt claim", [P(), child(9, "HIGHER", six)], {"would_claim_uc": False})
    add("E13 SCOT sav17000 6m", [P(), child(9, "HIGHER", six)], savings=17000, region="SCOTLAND")
    lines = table(labels, homes, BASIC + ["is_uc_eligible", "household_net_income"])
    for y in (2017, 2021, 2023, 2025):
        sim = Simulation(situation=build([([dict(age=40), child(9)], {}, {})], y))
        w = sim.tax_benefit_system.parameters(f"{y}-04-30").gov.dwp.dla.self_care.higher
        h = [([dict(age=40), child(9, "HIGHER", round(w * 26, 2))], {}, {"savings": 17000}),
             ([dict(age=70), child(9, "HIGHER", round(w * 26, 2))], {}, {"savings": 0})]
        lines += table([f"E{y} sav17000 6m", f"E{y} age70 6m"], h, BASIC[:2], y)
    one = [([P(), child(9, "HIGHER", six)], {}, {"savings": 17000, "region": "SCOTLAND"})]
    lines += table(["E14 passports SCOT sav17000"], one, ["universal_credit", "scottish_child_payment", "winter_heating_payment", "cold_weather_payment", "council_tax_reduction"])
    old = [([dict(age=40, private_pension_income=0.0), child(9, "HIGHER", round(114.60 * 26, 2))], {"is_uc_eligible": False}, {})]
    lines += table(["E15 is_uc_eligible entered False"], old, BASIC[:2])
    show(lines)


def fam(pension, amount, **unit):
    return ([dict(age=58, private_pension_income=pension), child(9, "HIGHER", amount)], unit, {})


def test_reforms():
    lines = []
    two, full = cash(HI, 2), cash(HI, 12)
    homes = [fam(9883.68, two), fam(9883.68, full), fam(20000.0, two)]
    labels = ["2m pen 9883.68", "12m pen 9883.68", "2m pen 20000"]
    lines += table(["R0 " + l for l in labels], homes, BASIC)

    def neutral(name):
        class R(Reform):
            def apply(self):
                self.neutralize_variable(name)
        return R

    for name in ("uc_income_reduction", "uc_disability_elements", "uc_maximum_amount", "uc_unearned_income", "universal_credit_pre_benefit_cap", "uc_standard_allowance"):
        lines += table([f"R1 neutral {name} " + l for l in labels], homes, BASIC, reform=neutral(name))

    class uc_income_reduction(Variable):
        value_type = float
        entity = BenUnit
        definition_period = YEAR
        label = "half taper"

        def formula(benunit, period, parameters):
            return min_(benunit("uc_maximum_amount", period), 0.5 * benunit("uc_unearned_income", period))

    class H(Reform):
        def apply(self):
            self.update_variable(uc_income_reduction)

    lines += table(["R2 half of income " + l for l in labels], homes, BASIC, reform=H)

    class is_uc_eligible(Variable):
        value_type = bool
        entity = BenUnit
        definition_period = YEAR
        label = "nobody"

        def formula(benunit, period, parameters):
            return benunit("uc_standard_allowance", period) < 0

    class N(Reform):
        def apply(self):
            self.update_variable(is_uc_eligible)

    lines += table(["R3 nobody eligible " + l for l in labels], homes, BASIC, reform=N)
    sup = [fam(9883.68, two, uc_income_reduction=100.0), fam(9883.68, full, uc_income_reduction=100.0)]
    lines += table(["R4 entered reduction 100 2m", "R4 12m"], sup, BASIC)
    for name, v in (("uc_earned_income", 5000.0), ("uc_earned_income_before_work_allowance", 13520.0), ("uc_unearned_income", 9000.0)):
        h = [([dict(age=58, employment_income=9000.0), child(8, "HIGHER", two)], {name: v}, {})]
        lines += table([f"R5 entered {name} {v}"], h, BASIC)

    class uc_individual_earned_income_before_mif(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "gross"

        def formula(person, period, parameters):
            return person("employment_income", period)

    class G(Reform):
        def apply(self):
            self.update_variable(uc_individual_earned_income_before_mif)

    h = [([dict(age=58, employment_income=24000.0), child(8, "HIGHER", two)], {}, {})]
    lines += table(["R6 gross earnings replaced"], h, BASIC + ["uc_earned_income"], reform=G)
    for path, v in (("gov.dwp.universal_credit.means_test.reduction_rate", 0.0), ("gov.dwp.universal_credit.means_test.reduction_rate", 0.63), ("gov.dwp.universal_credit.means_test.work_allowance.without_housing", 0), ("gov.dwp.universal_credit.elements.child.severely_disabled.amount", 0), ("gov.dwp.universal_credit.means_test.capital.limit", 1000000)):
        r = Reform.from_dict({path: {"2026-01-01.2026-12-31": v}}, country_id="uk")
        lines += table([f"R7 {path[-40:]}={v}"], [([dict(age=58, employment_income=24000.0, private_pension_income=3000.0), child(8, "HIGHER", two)], {}, {"savings": 17000.0 if "limit" in path else 0.0})], BASIC + ["uc_earned_income"], reform=r)
    show(lines)


def test_named():
    L, H = [], []

    def add(label, people, **unit):
        L.append(label)
        H.append((people, unit, {}))

    def A(age=58, pen=0.0, pay=0.0, **k):
        return dict(age=age, private_pension_income=pen, employment_income=pay, **k)

    add("N1 want 839.82", [A(pen=9883.68), child(9, "HIGHER", 993.20)])
    add("N2 want 1032.39", [A(pen=13546.08), child(9, "MIDDLE", 5466.50)])
    add("N3 want 103.53", [A(pen=10546.08), child(9, "MIDDLE", 2326.57)])
    add("N5 want 0 (London former 2p)", [A(pen=8168.76, pay=24000.0), child(8, "HIGHER", 993.20)])
    add("H1 1m want 243.55", [A(30, pen=12000.0), child(5, "HIGHER", cash(HI, 1))])
    add("H2 couple 2m low want 171.40", [A(40, pen=12600.0), A(38), child(6, "MIDDLE", cash(MID, 2))])
    add("H3 6m pay12000 pen6000 want 3920.34", [A(45, pen=6000.0, pay=12000.0), child(6, "HIGHER", cash(HI, 6))])
    for d, w in ((1243.54, .11), (1243.55, 0), (1243.56, 0), (728.83, 5661.93), (728.84, 5661.81), (728.85, 5661.70)):
        add(f"H4 11m pen {d} want {w}", [A(44, pen=round(12 * d, 2)), child(6, "HIGHER", cash(HI, 11))])
    add("H5 10 high 2 low pen900 want 3435.50", [A(50, pen=10800.0), child(8, "MIDDLE", 5630.73)])
    add("H10 leaver, younger 6m pen950 want 3520.70", [A(50, pen=11400.0), dict(age=16, months_since_last_birthday=7, current_education="NOT_IN_EDUCATION"), child(9, "HIGHER", cash(HI, 6))])
    lines = table(L, H, ["universal_credit", "uc_deductions", "uc_income_reduction", "uc_earned_income", "cold_weather_payment"])
    L, H = [], []
    D = lambda r: dict(uc_has_deduction=r > 0, uc_deduction_rate=r)
    add("N4 want 712.34", [A(pen=9883.68), child(9, "HIGHER", 993.20)], **D(.15))
    add("H6 debts5 3m two kids want 1278.72", [A(33, pen=13200.0), child(7), child(4, "HIGHER", cash(HI, 3))], **D(.05))
    add("H7 debts15 award3.55 6m want 0.06", [A(33, pen=14880.0), child(7, "HIGHER", cash(HI, 6))], **D(.15))
    lines += table(L, H, ["universal_credit", "uc_deductions", "uc_income_reduction"])
    L, H = [], []
    add("H8 childcare 700.07 4m want 1516.44", [A(31, pen=15600.0, pay=12000.0), child(3, "HIGHER", cash(HI, 4), childcare_expenses=8400.84)])
    for x in (0, 1, 7, 10, 20):
        add(f"C{x} want pre {((72884 + up(Fr((50000 + x) * 85, 100))) * 12 + 2 * 51471) / 100}", [A(58, pay=6000.0), child(8, "HIGHER", 993.20, childcare_expenses=12 * (500 + x / 100))], **D(.15))
    H[0][1].update(D(0))
    lines += table(L, H, BASIC + ["uc_deductions", "uc_earned_income"])
    st = [([A(28, pen=7200.0, student_loan_counted_for_benefits=4500.0, uc_student_income_assessment_periods=8), child(6, "HIGHER", cash(HI, 6))], {}, {"region": "WALES"})]
    lines += table(["H9 student want 1661.66"], st, ["universal_credit", "uc_student_income", "uc_student_income_reduction"])
    sc = [([A(44, pen=10000.0), dict(age=7, cdp_care_category="MIDDLE", cdp_care=cash(MID, 6))], {}, {"region": "SCOTLAND"})]
    lines += table(["H11 scot low 6m want 361.80"], sc, ["universal_credit", "scottish_child_payment"])
    for e, w in ((33008.16, .02), (33008.28, .02), (33008.40, 0), (33008.52, 0)):
        s2 = [([dict(age=58, private_pension_income=1453.92, uc_individual_earned_income=e), dict(age=8, cdp_care_category="HIGHER", cdp_care=993.20)], {}, {"region": "SCOTLAND"})]
        lines += table([f"S {e} want {w}"], s2, ["universal_credit", "scottish_child_payment", "winter_heating_payment"])
    show(lines)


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


def report(tag, got, want, notes):
    got = np.round(np.asarray(got) * 100).astype(int)
    want = np.asarray(want)
    gap = got - want
    worst = np.argsort(-np.abs(gap))[:4]
    return [
        f"{tag} n={len(got)} exact={int((gap == 0).sum())} within6p={int((np.abs(gap) <= 6).sum())} over={int((gap > 6).sum())} under={int((gap < -6).sum())} sumgap={gap.sum() / 100:.2f} sumabs={np.abs(gap).sum() / 100:.2f}",
        *[f"{tag} worst {gap[i]}p got {got[i]} want {want[i]} {notes[i]}" for i in worst if gap[i]],
    ], got


def test_random():
    rng = rnd.Random(20270102)
    lines = []
    for year, n, extra in [(2026, 400, "debt"), (2026, 200, "savings")] + [(y, 40, "debt") for y in STD if y != 2026]:
        probe = Simulation(situation=build([([dict(age=40)], {}, {})], year))
        sc = probe.tax_benefit_system.parameters(f"{year}-04-30").gov.dwp.dla.self_care
        rate = {"HIGHER": round(sc.higher * 100), "MIDDLE": round(sc.middle * 100)}
        homes, want, notes = [], [], []
        for _ in range(n):
            couple = rng.random() < 0.4
            k = rng.choice([1, 1, 2, 2, 3] if year == 2026 else [1, 2])
            people = [dict(age=rng.randint(30, 60), private_pension_income=0.0)]
            if couple:
                people.append(dict(age=rng.randint(30, 60), private_pension_income=0.0))
            kids = []
            for _k in range(k):
                age = rng.randint(3, 8) if year == 2026 else rng.randint(10, 14)
                cat = rng.choice(["HIGHER", "MIDDLE", "NONE"])
                m = rng.randint(1, 12)
                if cat == "NONE":
                    kids.append((0, 0))
                    people.append(child(age))
                else:
                    kids.append((m, 0) if cat == "HIGHER" else (0, m))
                    people.append(child(age, cat, cash(rate[cat], m)))
            s1, s2, f, o, lo, hi = STD[year]
            ordinary = (s2 if couple else s1) + f + (k - 1) * o
            income = max(0, 12 * (ordinary + rng.randint(-30000, 90000)) + rng.randint(0, 11))
            people[0]["private_pension_income"] = income / 100
            debt = rng.choice([0, 0, "0.05", "0.1", "0.15", "0.25"]) if extra == "debt" else 0
            save = rng.choice([0, 5999, 6000, 6001, 9000, 15999, 16000, 16001, 20000, 300000]) if extra == "savings" else 0
            tariff = max(0, -(-(save - 6000) // 250)) * 435
            region = rng.choice(["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"])
            if region == "SCOTLAND":
                if year != 2026:
                    region = "LONDON"
                else:
                    for p in people:
                        if "dla_sc" in p:
                            p["cdp_care"] = p.pop("dla_sc")
                            p["cdp_care_category"] = p.pop("dla_sc_category")
            homes.append((people, dict(uc_has_deduction=bool(debt), uc_deduction_rate=float(debt)), dict(region=region, savings=float(save))))
            want.append(law(year, couple, kids, income, Fr(debt), tariff, save > 16000))
            notes.append(f"couple={couple} kids={kids} income={income} debt={debt} sav={save} {region}")
        try:
            uc, pre, red, mx, ded, cap = run(homes, BASIC + ["uc_deductions", "uc_benefit_cap_reduction_after_floor"], year)
        except Exception as e:  # noqa
            lines.append(f"{year}{extra} STOP {type(e).__name__} {str(e)[:200]}")
            continue
        part, got = report(f"{year}{extra}", uc, want, notes)
        lines += part
        fit = pre - (mx - red)
        lines.append(f"{year}{extra} pre-(max-red) min {fit.min():.4f} max {fit.max():.4f} red<0 {int((red < -1e-4).sum())} uc<0 {int((uc < 0).sum())} split gap {np.abs(uc - np.maximum(pre - ded - cap, 0)).max():.4f} cap>0 {int((cap > 0).sum())}")
        np_w = np.asarray(want)
        err = np.abs(got - np_w)
        lines.append(f"{year}{extra} err " + hashlib.sha1(err.tobytes()).hexdigest()[:8] + " " + ",".join(map(str, err)))
    show(lines)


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


def test_others():
    rng = rnd.Random(4157)
    lines = []
    names = BASIC + ["uc_deductions", "household_net_income", "council_tax_reduction", "scottish_child_payment"]
    for year in (2018, 2020, 2021, 2023, 2026):
        plain = [worker(rng, False) for _ in range(60)]
        for h in plain:
            h[2]["rent"] = float(rng.choice([0, 7200, 9999.96])) if h[2]["tenure_type"] == "RENT_PRIVATELY" else 0.0
        mixed = plain + [worker(rng, True)]
        for tag, homes in (("alone", plain), ("beside", mixed)):
            try:
                cols = run(homes, names, year)
                lines.append(f"O {year} {tag} " + " ".join(hashlib.sha1(c[:60].astype(np.float32).tobytes()).hexdigest()[:6] + f":{c[:60].sum():.2f}" for c in cols))
            except Exception as e:  # noqa
                fr = [f"{f.filename.split('/')[-1]}:{f.lineno}" for f in traceback.extract_tb(e.__traceback__)][-3:]
                lines.append(f"O {year} {tag} STOP {type(e).__name__} {str(e)[:150]} {fr}")
    # Earnings put together from parts against the stored yearly earnings.
    homes = [worker(rng, True) for _ in range(250)]
    uc, pre, red, mx, earn, other, high, low, claims = run(homes, BASIC + ["uc_earned_income", "uc_unearned_income", "uc_disability_elements", "uc_child_element", "forgoes_universal_credit_for_tax_free_childcare"])
    want = []
    for i, (people, _, _) in enumerate(homes):
        kids = [p for p in people if "dla_sc" in p]
        add = np.zeros(12)
        for c in kids:
            if c["dla_sc_category"] == "NONE":
                continue
            r, a = (114.60, 514.71) if c["dla_sc_category"] == "HIGHER" else (76.70, 164.79)
            m = round(c["dla_sc"] / (r * 52) * 12)
            add[:m] += a
        rest = (mx[i] - add.sum()) / 12
        t = up(Fr(str(round(float(earn[i]), 2))) * 55 / 12) / 100
        u = up(Fr(str(round(float(other[i]), 2))) * 100 / 12) / 100
        want.append(0 if claims[i] else round(sum(max(0, round(rest + a, 2) - t - u) for a in add) * 100))
    notes = [str([{k: v for k, v in p.items() if v} for p in h[0]])[:200] for h in homes]
    part, got = report("P earnings", pre, want, notes)
    lines += part
    fit = pre - (mx - red)
    lines.append(f"P pre-(max-red) min {fit.min():.4f} max {fit.max():.4f} red<0 {int((red < 0).sum())} forgoes {int(claims.sum())}")
    # Minimum income floor.
    L, H = [], []
    for prof in (0.0, 3000.0, 12000.0, 25000.0):
        L.append(f"M profit {prof} 6m high")
        H.append(([dict(age=40, self_employment_income=prof, hours_worked=40 * 52.0), child(8, "HIGHER", cash(HI, 6))], {}, {}))
        L.append(f"M couple profit {prof} 6m high")
        H.append(([dict(age=40, self_employment_income=prof, hours_worked=40 * 52.0), dict(age=40, self_employment_income=0.0, hours_worked=0.0), child(8, "HIGHER", cash(HI, 6))], {}, {}))
    lines += table(L, H, ["universal_credit", "uc_earned_income", "uc_maximum_amount", "uc_minimum_income_floor"])
    show(lines)


def test_more():
    def A(age=58, pen=0.0, pay=0.0, **k):
        return dict(age=age, private_pension_income=pen, employment_income=pay, **k)

    six = cash(HI, 6)
    S = lambda cat="HIGHER", m=6, r=HI, age=9: dict(age=age, cdp_care_category=cat, cdp_care=cash(r, m))
    homes = [([A(40), S()], {}, {"region": "SCOTLAND", "savings": 17000.0}), ([A(70), S()], {}, {"region": "SCOTLAND", "savings": 0.0}), ([A(40), S(m=2)], {}, {"region": "SCOTLAND", "savings": 17000.0}), ([A(40, pay=30000.0), S()], {}, {"region": "SCOTLAND", "savings": 17000.0})]
    names = ["universal_credit", "scottish_child_payment", "winter_heating_payment", "cold_weather_payment", "best_start_foods", "council_tax_reduction", "household_net_income"]
    lines = []
    for i, h in enumerate(homes):
        try:
            sim = Simulation(situation=build([h]))
            vals = []
            for n in names:
                try:
                    vals.append(f"{n}={np.asarray(sim.calculate(n, Y)).sum():.2f}")
                except Exception as e:  # noqa
                    vals.append(f"{n}:{type(e).__name__}")
            lines.append(f"X{i} scot ineligible " + " ".join(vals))
        except Exception as e:  # noqa
            lines.append(f"X{i} STOP {type(e).__name__} {str(e)[:200]}")
    L = ["N1 want 839.82", "N2 want 1032.39", "N3 want 103.53", "N5 want 0", "H1 want 243.55"]
    H = [([A(pen=9883.68), child(9, "HIGHER", 993.20)], {}, {}), ([A(pen=13546.08), child(9, "MIDDLE", 5466.50)], {}, {}), ([A(pen=10546.08), child(9, "MIDDLE", 2326.57)], {}, {}), ([A(pen=8168.76, pay=24000.0), child(8, "HIGHER", 993.20)], {}, {}), ([A(30, pen=12000.0), child(5, "HIGHER", cash(HI, 1))], {}, {})]
    lines += table(L, H, ["universal_credit", "cold_weather_payment"])
    lines += table(["H8b childcare pay6000 want 2345.64"], [([A(31, pen=15600.0, pay=6000.0), child(3, "HIGHER", cash(HI, 4), childcare_expenses=8400.84)], {}, {})], BASIC)
    cap = [([A(40), child(9, "HIGHER", cash(HI, 2))], {"uc_housing_costs_element": 24000.0}, {})]
    lines += table(["K cap"], cap, BASIC + ["uc_benefit_cap_reduction"])
    out = [([A(40, pen=18569.88), child(6, "HIGHER", six), child(4, "HIGHER", six)], {}, {})]
    lines += table(["T twins want 3088.26 together"], out, BASIC)
    for y in (2021,):
        w = [([dict(age=40, self_employment_income=3000.0, hours_worked=2080.0), child(10, "HIGHER", 2329.60)], {}, {})]
        lines += table([f"M{y} floor 6m"], w, BASIC + ["uc_earned_income", "uc_minimum_income_floor"], y)
    for cat, v, r, hi in (("HIGHER", 993.20, .15, 0),):
        pass
    t = [([A(40, pay=6000.0), child(9, "HIGHER", six)], {}, {"savings": 17000.0})]

    class uc_income_reduction(Variable):
        value_type = float
        entity = BenUnit
        definition_period = YEAR
        label = "income pound for pound above 5000 a year"
        defined_for = "is_uc_eligible"

        def formula(benunit, period, parameters):
            return min_(benunit("uc_maximum_amount", period), max_(0, benunit("uc_unearned_income", period) - 5000))

    class D(Reform):
        def apply(self):
            self.update_variable(uc_income_reduction)

    lines += table(["R8 disregard 5000, 6m pen 15000 main 1834.34"], [([A(40, pen=15000.0), child(9, "HIGHER", six)], {}, {})], BASIC, reform=D)
    try:
        sim = Simulation(situation=build([([A(40), child(9)], {}, {}), ([A(40), child(9, "HIGHER", six)], {}, {"savings": 17000.0})]))
        lines.append("V two homes " + str(np.asarray(sim.calculate("universal_credit", Y)).tolist()))
    except Exception as e:  # noqa
        lines.append(f"V STOP {e}")
    show(lines)
