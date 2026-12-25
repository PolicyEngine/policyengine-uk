"""Throwaway reader's test: prints a table and fails on purpose. Not for merging."""

import warnings

import numpy as np
import pytest

from policyengine_uk import Simulation

warnings.filterwarnings("ignore")
V = ["household_net_income", "pension_credit", "pension_credit_income", "income_tax", "scottish_carer_supplement", "carer_support_payment", "housing_benefit", "council_tax_benefit", "winter_heating_payment", "winter_fuel_allowance", "tv_licence"]


def homes(year, region, cases, rent=0.0, ct=0.0, pc=True):
    p, b, h = {}, {}, {}
    for i, people in enumerate(cases):
        m = []
        for j, q in enumerate(people):
            p[f"p{i}_{j}"] = {k: {year: v} for k, v in q.items()}
            m.append(f"p{i}_{j}")
        b[f"b{i}"] = {"members": m, "would_claim_uc": {year: False}, "would_claim_pc": {year: pc}, "claims_all_entitled_benefits": {year: True}}
        h[f"h{i}"] = {"members": m, "region": {year: region}, "rent": {year: rent}, "tenure_type": {year: "RENT_FROM_COUNCIL"}, "council_tax": {year: ct}}
    return Simulation(situation={"people": p, "benunits": b, "households": h})


def row(s, year, v):
    e = s.tax_benefit_system.variables[v].entity.key
    return np.asarray(s.calculate(v, year) if e == "household" else s.calculate(v, year, map_to="household"), float)


@pytest.mark.parametrize("year", [2025, 2026, 2027])
def test_carer(year):
    rows = []
    for region in ("SCOTLAND",) if year != 2026 else ("SCOTLAND", "NORTH_EAST"):
        pens = list(range(6000, 13001, 250))
        mk = lambda x: [dict(age=72, state_pension_reported=0.0, private_pension_income=float(x), care_hours=40.0, would_claim_carers_allowance=True)]
        s = homes(year, region, [mk(x) for x in pens])
        t = {v: row(s, year, v) for v in V}
        d = np.diff(t["household_net_income"])
        rows.append(f"E   CARER {year} {region} scs {t['scottish_carer_supplement'][0]:.2f} csp {t['carer_support_payment'][0]:.2f} falls {int((d < -0.01).sum())} deepest {d.min():.2f} total drop {d[d < -0.01].sum():.2f}")
        for i in range(0, len(pens), 2):
            rows.append(f"E   C {year} {region[:3]} {pens[i]} " + " ".join(f"{t[v][i]:.2f}" for v in V[:4]))
        f = homes(year, region, [mk(x) for x in (8000, 10500, 11000)], rent=6000.0, ct=1800.0, pc=False)
        rows.append(f"E   NOPC {year} {region[:3]} HB {row(f, year, 'housing_benefit').round(2).tolist()} CTR {row(f, year, 'council_tax_benefit').round(2).tolist()}")
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


def test_wages():
    """HB Regs 2006 reg 36(3)(a): tax deducted from the wages. WPA is taxed through the wage's code."""
    rows = []
    for w in (0, 400, 5000):
        s = homes(2026, "NORTH_EAST", [[dict(age=45, employment_income=16000.0, weekly_hours=20.0, widowed_parents_allowance=float(w)), dict(age=8)]], rent=9000.0, ct=1800.0)
        g = lambda v: float(row(s, 2026, v)[0])
        code = max(0, 0.2 * (16000 - max(0, 12570 - w)))
        rows.append(f"E   WAGE wpa {w} HB net earnings {g('housing_benefit_net_earnings'):.2f} income {g('housing_benefit_applicable_income'):.2f} HB {g('housing_benefit'):.2f} tax {g('income_tax'):.2f} NI {g('national_insurance'):.2f}; tax a coded wage bears {code:.2f}")
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
