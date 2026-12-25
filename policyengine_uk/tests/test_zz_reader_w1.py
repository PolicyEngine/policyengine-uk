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



OLD = {"gov.economic_assumptions.yoy_growth.obr.private_pension_index": {"2035-01-01.2074-12-31": 0.0229}}
PARTS = ["private_pension_income", "income_tax", "universal_credit", "pension_credit", "housing_benefit", "council_tax_benefit", "winter_fuel_allowance", "tv_licence", "gov_tax", "household_benefits"]


@pytest.mark.parametrize("entry", [2026, 2034, 2035])
def test_losers(entry):
    years = sorted({entry, 2035, 2036, 2040, 2060, 2074})
    sit = make(entry, years, 700)
    new, old = Simulation(situation=sit), Simulation(situation=sit, reform=OLD)
    homes = list(sit["households"])
    neg = np.array([any(sit["people"][m].get("private_pension_income", {entry: 0})[entry] < 0 for m in sit["households"][h]["members"]) for h in homes])
    has = np.array([any(sit["people"][m].get("private_pension_income", {entry: 0})[entry] > 0 for m in sit["households"][h]["members"]) for h in homes])
    rows = []
    for y in years:
        d = {n: np.asarray(new.calculate(n, y, map_to="household"), dtype=float) - np.asarray(old.calculate(n, y, map_to="household"), dtype=float) for n in ["household_net_income", *PARTS]}
        net = d["household_net_income"]
        lose = net < -0.05
        rows.append(f"LOSE {entry}->{y} gain {int((net > 0.05).sum())} lose {int(lose.sum())}, of them without a negative pension {int((lose & ~neg).sum())}; moved with no pension {int(((np.abs(net) > 0.05) & ~has & ~neg).sum())}; net {net.min():.2f}..{net.max():.2f}; pension change {d['private_pension_income'].min():.2f}..{d['private_pension_income'].max():.2f}")
        for i in np.argsort(net)[:40]:
            if lose[i] and not neg[i] and len(rows) < 26:
                rows.append(f"  home {i} net {net[i]:.2f} " + " ".join(f"{n[:16]} {d[n][i]:.2f}" for n in PARTS if abs(d[n][i]) > 0.01))
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
