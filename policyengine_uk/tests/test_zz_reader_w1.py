"""Throwaway reader's test: prints tables. Not for merging."""

import zlib

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

SYS = CountryTaxBenefitSystem()
OBR = SYS.parameters.gov.economic_assumptions
REGIONS = ["LONDON", "WALES", "NORTHERN_IRELAND", "SCOTLAND"]
OUT = ["household_net_income", "gov_spending", "gov_tax", "income_tax", "universal_credit", "pension_credit", "housing_benefit", "council_tax_benefit", "winter_fuel_allowance", "tv_licence", "student_loan_repayments", "child_benefit"]


def test_index():
    g, i, r = OBR.yoy_growth.obr.private_pension_index, OBR.indices.obr.private_pension_index, OBR.yoy_growth.obr.rpi
    rows = ["IDX growth " + " ".join(f"{y}:{g(str(y)):.4f}" for y in (*range(2015, 2042), 2050, 2072, 2073, 2074, 2075, 2080))]
    rows.append("IDX level " + " ".join(f"{y}:{i(str(y)):.5f}" for y in (*range(2015, 2042), 2050, 2072, 2073, 2074, 2075, 2080)))
    wrong = [y for y in range(2020, 2075) if abs(g(str(y)) - min(r(str(y - 1)), 0.05)) > 1e-9]
    rows.append(f"IDX years not last year's RPI capped at 5%: {wrong}")
    rows.append(f"IDX last listed: growth {max(v.instant_str for v in g.values_list)}, level {max(v.instant_str for v in i.values_list)}, rpi {max(v.instant_str for v in r.values_list)}")
    level, best = 1.0, (0, 0)
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


def make(entry, years, n=160):
    r = np.random.default_rng(entry)
    ppl, bus, hhs = {}, {}, {}
    for h in range(n):
        names = []
        for f in range(1 + int(r.random() < 0.25)):
            mem = []
            for a in range(1 + int(r.random() < 0.5)):
                k = f"h{h}f{f}a{a}"
                age = int(r.choice([45, 58, 67, 72, 80]))
                ppl[k] = {
                    "age": {y: age for y in years},
                    "private_pension_income": {entry: float(r.choice([0, 0, 100, 3000, 6000, 12_570, 50_270, 125_140, -500]))},
                    "state_pension": {y: (float(r.choice([0, 6000, 11_000])) if age >= 67 else 0.0) for y in years},
                    "employment_income": {y: float(r.choice([0, 0, 12_000, 30_000])) for y in years},
                }
                mem.append(k)
            for c in range(int(r.random() < 0.2)):
                k = f"h{h}f{f}c{c}"
                ppl[k] = {"age": {y: 9 for y in years}}
                mem.append(k)
            bus[f"h{h}f{f}"] = {"members": mem}
            names += mem
        hhs[f"h{h}"] = {"members": names, "region": {y: REGIONS[h % 4] for y in years}, "tenure_type": {y: ["RENT_FROM_COUNCIL", "OWNED_OUTRIGHT"][h % 2] for y in years}, "rent": {y: 5000.0 * (h % 2 == 0) for y in years}, "council_tax": {y: 1500.0 for y in years}}
    return {"people": ppl, "benunits": bus, "households": hhs}


REFORM = {"gov.economic_assumptions.yoy_growth.obr.rpi": {"2036-01-01.2080-12-31": 0.10}}
REFORM2 = {"gov.economic_assumptions.yoy_growth.obr.private_pension_index": {"2036-01-01.2036-12-31": 0.03}}


@pytest.mark.parametrize("entry,years,name", [(2015, range(2015, 2035, 3), "none"), (2026, (2026, 2030, 2034, 2035, 2036, 2040, 2060, 2074, 2076), "none"), (2034, (2034, 2035, 2040), "none"), (2035, (2035, 2036, 2040), "none"), (2034, (2036, 2037, 2040), "rpi"), (2034, (2036, 2037, 2040), "idx")])
def test_mix(entry, years, name):
    years = list(years)
    ref = {"rpi": REFORM, "idx": REFORM2}.get(name)
    s = Simulation(situation=make(entry, sorted({entry, *years})), **({"reform": ref} if ref else {}))
    rows = []
    for y in years:
        c, cells = 0, []
        pen = np.asarray(s.calculate("private_pension_income", y), dtype=float)
        for n in OUT:
            if n not in SYS.variables:
                continue
            v = np.asarray(s.calculate(n, y), dtype=float)
            c = zlib.crc32(np.round(v, 1).astype(np.float32).tobytes(), c)
            if n in ("household_net_income", "income_tax", "universal_credit", "pension_credit", "housing_benefit", "council_tax_benefit"):
                cells.append(f"{n[:14]} {v.sum():.0f}")
        net = np.asarray(s.calculate("household_net_income", y), dtype=float)
        rows.append(f"MIX {name} {entry}->{y} {c:08x} pension {pen.sum():.0f} neg {pen.min():.2f} " + " ".join(cells) + " first " + ",".join(f"{x:.0f}" for x in net[:14]))
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


def test_pr_examples():
    rows = []
    for extra in ({}, {"employment_income": {2040: 30_000.0}}):
        s = Simulation(situation={"people": {"p": {"age": {2034: 65, 2040: 71}, "private_pension_income": {2034: 10_000.0}, **extra}}, "benunits": {"b": {"members": ["p"]}}, "households": {"h": {"members": ["p"]}}})
        rows.append(f"EX {extra} " + " ".join(f"{n} {float(s.calculate(n, 2040)[0]):.2f}" for n in ("private_pension_income", "pension_credit", "income_tax", "household_net_income")))
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
