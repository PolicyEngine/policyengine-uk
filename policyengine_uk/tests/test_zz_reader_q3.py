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
    table((headtohead, stored))


