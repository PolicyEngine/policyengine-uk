"""Throwaway comparison, not for merging."""
import zlib
from collections import Counter

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

COND = "wales_childcare_offer_parent_condition"
BASE = {"child_benefit": 0, "would_claim_uc": False}


def sim(year, fams, reform=None):
    """fams: list of (members, benunit, region). Two benunits: benunit may be a list of (members, benunit)."""
    people, bens, houses = {}, {}, {}
    d = lambda x: {k: {year: v} for k, v in x.items()}
    for i, (units, region) in enumerate(fams):
        allnames = []
        for u, (members, ben) in enumerate(units):
            names = [f"p{i}_{u}_{j}" for j in range(len(members))]
            for n, m in zip(names, members):
                people[n] = d({"age": 40, **m})
            bens[f"b{i}_{u}"] = {"members": names, **d(ben)}
            allnames += names
        houses[f"h{i}"] = {"members": allnames, **d({"region": region})}
    return Simulation(situation={"people": people, "benunits": bens, "households": houses}, reform=reform)


def firsts(fams):
    out, n = [], 0
    for units, _ in fams:
        out.append(n)
        n += sum(len(m) for m, _ in units)
    return np.array(out)


LEAF = ["pip_dl", "pip_m", "dla_sc", "dla_m", "attendance_allowance", "winter_fuel_payment", "sda", "bsp",
        "iidb", "maternity_allowance", "afcs", "carers_allowance", "state_pension", "jsa_contrib",
        "esa_contrib_reported", "widowed_parents_allowance", "incapacity_benefit", "carer_support_payment",
        "scottish_carer_supplement", "statutory_sick_pay", "statutory_maternity_pay", "statutory_paternity_pay"]


def pence_of(s, year, idx, names):
    tot = np.zeros(len(idx))
    raw = np.zeros(len(idx))
    for n in names:
        v = np.asarray(s.calculate(n, year), dtype=np.float64)[idx]
        tot += np.rint(v * 100)
        raw += v * 100
    return tot, raw


def kinds(year):
    cats = ["NONE", "STANDARD", "ENHANCED"]
    for a in cats:
        for b in cats:
            if a != "NONE" or b != "NONE":
                yield f"PIP {a[:3]}/{b[:3]}", {"pip_dl_category": a, "pip_m_category": b}
    for a in ["NONE", "LOWER", "MIDDLE", "HIGHER"]:
        for b in ["NONE", "LOWER", "HIGHER"]:
            if a != "NONE" or b != "NONE":
                yield f"DLA {a[:3]}/{b[:3]}", {"dla_sc_category": a, "dla_m_category": b}
    yield "SDA", {"sda_reported": 1000}
    yield "AA age 70", {"age": 70, "aa_category": "HIGHER"}
    yield "State pension 70", {"age": 70, "state_pension_reported": 9000.15}
    yield "BSP reported", {"bsp_reported": 1200.10}
    yield "stat pay x3", {"statutory_sick_pay": 73.74, "statutory_maternity_pay": 5722.53, "statutory_paternity_pay": 301.19}


def target(lines):
    rng = np.random.default_rng(77)
    total = Counter()
    ex = []
    for year in (2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026):
        base = list(kinds(year))
        for shape in ("lone", "couple", "loneCB2"):
            def fam(inc, shape=shape):
                m = [inc]
                if shape == "couple":
                    m.append({"employment_income": 20_000})
                m.append({"age": 3})
                ben = dict(BASE)
                if shape == "loneCB2":
                    m.append({"age": 8})
                    ben = {"would_claim_child_benefit": True, "would_claim_uc": False}
                return ([(m, ben)], "WALES")
            first = [fam({"employment_income": 90_000, **k}) for _, k in base]
            s = sim(year, first)
            idx = firsts(first)
            ben, _ = pence_of(s, year, idx, LEAF)
            if shape == "loneCB2":
                ben = ben + np.rint(np.asarray(s.calculate("child_benefit", year), dtype=np.float64) * 100)
            fams, truth, tag = [], [], []
            for (name, k), b in zip(base, ben):
                for penny in (-1, 0, 1):
                    for split in range(4):
                        left = int(100_000_00 + penny - b)
                        inc = dict(k)
                        if split:
                            x = int(rng.integers(100, 9_000_00))
                            inc["savings_interest_income"] = x / 100
                            left -= x
                        inc["employment_income"] = left / 100
                        fams.append(fam(inc))
                        truth.append(penny <= 0)
                        tag.append((name, year, shape, penny, split, b / 100))
            s = sim(year, fams)
            idx = firsts(fams)
            b2, _ = pence_of(s, year, idx, LEAF)
            got = np.asarray(s.calculate(COND, year))[idx]
            for t, g, w, bb in zip(tag, got, truth, b2):
                exp = t[5] * 100
                if shape != "loneCB2" and abs(bb - exp) > 0.5:
                    total["benefit moved"] += 1
                    continue
                total["cases"] += 1
                if g != w:
                    total["wrong"] += 1
                    total[f"wrong {t[0]}"] += 1
                    total[f"wrong year {year}"] += 1
                    if t[4] == 0:
                        total["wrong with pay only"] += 1
                        ex.append(f"{t[0]} {year} {t[2]} pen{t[3]:+d} ben{t[5]:.2f}={bool(g)}")
    lines.append("TARGET " + "; ".join(f"{k}={v}" for k, v in sorted(total.items())))
    lines.append("EX " + " | ".join(ex[:70]))


def general(lines):
    regions = ["WALES", "WALES", "LONDON", "SCOTLAND", "NORTHERN_IRELAND"]
    for year in range(2015, 2031):
        rng = np.random.default_rng(year * 31)
        fams = []
        for i in range(90):
            units = []
            for u in range(1 + (rng.random() < 0.3)):
                def adult():
                    pay = rng.choice([0, 0, 7000, 9000, 15000, 30000, 60000, 99000, 100000, 101000, 140000, -500])
                    a = {"age": int(rng.integers(17, 72)), "employment_income": float(max(0, pay) + (round(rng.random() * 100, 2) if pay > 0 else 0))}
                    if rng.random() < 0.3:
                        a["self_employment_income"] = round(float(rng.normal(3000, 9000)), 2)
                    if rng.random() < 0.3:
                        a["savings_interest_income"] = round(float(rng.random() * 3000), 2)
                    if rng.random() < 0.2:
                        a["private_pension_income"] = round(float(rng.random() * 9000), 2)
                    if rng.random() < 0.2:
                        a["maintenance_income"] = round(float(rng.random() * 9000), 2)
                    if rng.random() < 0.15:
                        a["pip_dl_category"] = "ENHANCED"
                        a["pip_m_category"] = "STANDARD"
                    if rng.random() < 0.15:
                        a["property_income"] = round(float(rng.normal(0, 5000)), 2)
                    if rng.random() < 0.1:
                        a["current_education"] = "TERTIARY"
                    if rng.random() < 0.1:
                        a["statutory_maternity_pay"] = round(float(rng.random() * 6000), 2)
                    return a
                m = [adult() for _ in range(1 + (rng.random() < 0.5))]
                m += [{"age": int(rng.integers(0, 12))} for _ in range(int(rng.integers(0, 4)))]
                units.append((m, {}))
            fams.append((units, str(regions[int(rng.integers(0, 5))])))
        s = sim(year, fams)
        c = np.asarray(s.calculate(COND, year)).astype(int)
        o = np.asarray(s.calculate("wales_childcare_offer", year))
        n = np.asarray(s.calculate("household_net_income", year), dtype=np.float32)
        lines.append(f"GEN {year} people={len(c)} true={c.sum()} crc={zlib.crc32(c.tobytes())} offer={o.sum():.2f} paid={int((o>0).sum())} crcnet={zlib.crc32(n.tobytes())}")


def minimum(lines):
    for year in range(2019, 2031):
        cnt = Counter()
        ages = [16, 17, 18, 20, 21, 22, 23, 24, 25, 40]
        first = [([([{"age": a}, {"age": 3}], BASE)], "WALES") for a in ages]
        s = sim(year, first)
        mw = np.asarray(s.calculate("minimum_wage", year), dtype=np.float64)[firsts(first)]
        fams, truth, tag = [], [], []
        rng = np.random.default_rng(year)
        for a, w in zip(ages, mw):
            wp = round(w * 100)
            if abs(wp - w * 100) > 1e-3:
                cnt["fraction wage"] += 1
                continue
            least = wp * 16 * 52
            for penny in (-1, 0, 1):
                for j in range(12):
                    if j == 0:
                        inc = {"employment_income": (least + penny) / 100}
                    elif j == 1:
                        inc = {"self_employment_income": (least + penny) / 100}
                    elif j < 7:
                        x = int(rng.integers(1, least))
                        inc = {"employment_income": x / 100, "self_employment_income": (least + penny - x) / 100}
                    else:
                        x = int(rng.integers(100, 120_000_00))
                        inc = {"employment_income": (least + penny + x) / 100, "self_employment_income": -x / 100}
                    fams.append(([([{"age": a, **inc}, {"age": 3}], BASE)], "WALES"))
                    truth.append(penny >= 0)
                    tag.append("one" if j < 2 else "split" if j < 7 else "loss")
        if not fams:
            lines.append(f"MIN {year} {dict(cnt)}")
            continue
        s = sim(year, fams)
        c = np.asarray(s.calculate(COND, year))[firsts(fams)]
        for t, g, w in zip(tag, c, truth):
            cnt[t] += 1
            if g != w:
                cnt[f"wrong {t}"] += 1
        lines.append(f"MIN {year} {dict(sorted(cnt.items()))}")


def reforms(lines):
    from policyengine_uk.model_api import YEAR, Person, Variable

    class neutral(Reform):
        def apply(self):
            self.neutralize_variable("employment_benefits")

    class employment_benefits(Variable):
        value_type = float
        entity = Person
        label = "x"
        definition_period = YEAR

        def formula(person, period, parameters):
            return person("statutory_sick_pay", period) * 0

    class formula_reform(Reform):
        def apply(self):
            self.replace_variable(employment_benefits) if hasattr(self, "replace_variable") else self.update_variable(employment_benefits)

    class neutral_part(Reform):
        def apply(self):
            self.neutralize_variable("statutory_sick_pay")

    one = [([([{"employment_income": 99_000, "statutory_sick_pay": 5_000}, {"age": 3}], BASE)], "WALES")]
    for name, r in (("none", None), ("neutral total", neutral), ("formula total", formula_reform), ("neutral part", neutral_part)):
        try:
            v = sim(2026, one, r).calculate("wales_childcare_offer", 2026)[0]
        except Exception as e:
            v = f"{type(e).__name__}: {str(e)[:150]}"
        lines.append(f"REFORM {name}: {v}")
    for lim in (80_000.07, 80_000.3, 90_123.45, 100_000.01, 1e12, float("inf")):
        r = Reform.from_dict({"gov.welsh_government.childcare_offer.income.limit": {"2026-01-01.2027-12-31": lim}}, country_id="uk")
        base = lim if lim < 1e6 else 100_000
        fams = []
        for pen in (-1, 0, 1):
            p = round(base * 100) + pen
            fams.append(([([{"employment_income": p / 100}, {"age": 3}], BASE)], "WALES"))
            fams.append(([([{"employment_income": (p - 1234567) / 100, "savings_interest_income": 12345.67}, {"age": 3}], BASE)], "WALES"))
        c = np.asarray(sim(2026, fams, r).calculate(COND, 2026))[firsts(fams)]
        lines.append(f"LIMIT {lim}: {c.astype(int).tolist()}")
    # Universal Credit, maintenance and private transfers near the cap.
    for year in (2022, 2024, 2026):
        rng = np.random.default_rng(year + 5)
        fams = []
        for i in range(120):
            pay = round(float(rng.uniform(9500, 16000)), 2)
            fams.append(([([{"employment_income": pay, "maintenance_income": 60_000.0}, {"age": 3}, {"age": 9}], {"would_claim_uc": True})], "WALES"))
        s = sim(year, fams)
        idx = firsts(fams)
        uc = np.asarray(s.calculate("universal_credit", year), dtype=np.float64)
        cb = np.asarray(s.calculate("child_benefit", year), dtype=np.float64)
        shifted = []
        for i, (units, reg) in enumerate(fams):
            m = [dict(x) for x in units[0][0]]
            gap = 100_000 - uc[i] - cb[i] - m[0]["employment_income"]
            m[0]["maintenance_income"] = np.floor(gap * 100) / 100 + (i % 3 - 1) / 100
            shifted.append(([(m, units[0][1])], reg))
        s = sim(year, shifted)
        uc2 = np.asarray(s.calculate("universal_credit", year), dtype=np.float64)
        cb2 = np.asarray(s.calculate("child_benefit", year), dtype=np.float64)
        c = np.asarray(s.calculate(COND, year))[idx]
        tot = np.array([round(f[0][0][0][0]["employment_income"] * 100) + round(f[0][0][0][0]["maintenance_income"] * 100) for f in shifted]) + uc2 * 100 + cb2 * 100
        far = np.abs(tot - 100_000_00) > 0.02
        lines.append(f"UC {year} paid={int((uc2>0).sum())} admitted over={int((c & (tot>100_000_00) & far).sum())} refused within={int((~c & (tot<=100_000_00) & far).sum())} true={int(c.sum())} maxovr={tot[c].max()-1e7 if c.any() else 0:.3f}p")


def main_formula(s, year, idx):
    """Main's comparison, from the same simulation: every source added in 32 bits."""
    p = s.tax_benefit_system.parameters(f"{year}-06-01").gov.welsh_government.childcare_offer.income
    tot = np.zeros(len(np.asarray(s.calculate("employment_income", year))), dtype=np.float32)
    for n in p.gross_income_sources:
        tot = tot + np.asarray(s.calculate(n, year), dtype=np.float32)
    par = np.asarray(s.calculate("is_claimant_or_partner", year))
    ben = np.zeros(len(tot), dtype=np.float32)
    acc = None
    for n in p.benunit_gross_income_sources:
        x = np.asarray(s.calculate(n, year, map_to="person"), dtype=np.float32) if False else np.asarray(s.populations["person"].benunit(n, year), dtype=np.float32)
        ben = ben + x
    count = np.asarray(s.populations["person"].benunit.sum(par))
    share = np.where(par, ben / np.maximum(count, 1), 0)
    return (tot + share.astype(np.float32) <= np.float32(p.limit))[idx]


def headtohead(lines):
    rng = np.random.default_rng(4242)
    T = Counter()
    ex = []
    for year in (2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026):
        base = list(kinds(year))
        for shape in ("lone", "couple"):
            def fam(inc):
                m = [inc] + ([{"employment_income": 20_000}] if shape == "couple" else []) + [{"age": 3}]
                return ([(m, dict(BASE))], "WALES")
            first = [fam({"employment_income": 90_000, **k}) for _, k in base]
            s = sim(year, first)
            ben, _ = pence_of(s, year, firsts(first), LEAF)
            fams, truth, tag = [], [], []
            for (name, k), b in zip(base, ben):
                for penny in (-1, 0, 1):
                    for split in range(12):
                        left = int(100_000_00 + penny - b)
                        inc = dict(k)
                        if split:
                            x = int(rng.integers(100, 9_000_00))
                            inc["savings_interest_income"] = x / 100
                            left -= x
                        inc["employment_income"] = left / 100
                        fams.append(fam(inc)); truth.append(penny <= 0); tag.append((name, year, shape, penny, split, b / 100, left / 100))
            s = sim(year, fams)
            idx = firsts(fams)
            got = np.asarray(s.calculate(COND, year))[idx]
            offer = np.asarray(s.calculate("wales_childcare_offer", year))
            old = main_formula(s, year, idx)
            for t, g, o, w, f in zip(tag, got, old, truth, offer):
                T["cases"] += 1
                T["main wrong"] += o != w
                T["here wrong"] += g != w
                T["disagree"] += g != o
                if g != w and o == w:
                    T["main right, here wrong"] += 1
                    T["  of these at " + str(t[3])] += 1
                    if t[4] == 0:
                        ex.append(f"{t[0]} {year} {t[2]} benefit {t[5]:.2f} pay {t[6]:.2f} here offer {f:.2f}")
                if g == w and o != w:
                    T["main wrong, here right"] += 1
    lines.append("H2H " + "; ".join(f"{a}={b}" for a, b in T.items()))
    for e in ex[:40]:
        lines.append("X " + e)


def stored(lines):
    s = sim(2021, [([([{"employment_income": 92_088.20, "pip_dl_category": "ENHANCED", "pip_m_category": "ENHANCED"}, {"age": 3}], BASE)], "WALES")])
    for n in ("pip_dl", "pip_m", "pip", "wales_childcare_offer"):
        lines.append(f"S {n} {float(s.calculate(n, 2021)[0]):.7f}")




def table(parts):
    lines = []
    for f in parts:
        try:
            f(lines)
        except Exception:
            import traceback
            lines.append(f"{f.__name__} CRASH " + traceback.format_exc()[-900:].replace("\n", " / "))
    print("\n".join("ZZ " + x[i:i + 380] for x in lines for i in range(0, len(x), 380)))
    pytest.fail("table")


def test_one():
    table((target, minimum))


def test_two():
    table((headtohead, reforms))
