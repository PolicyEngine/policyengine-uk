"""Throwaway: does the first filter miss a landlord whose investment relief covers the tax?"""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from zz_v3_sums import PAY, build, law


def draw(year, nation, n, seed):
    r = np.random.default_rng([seed, year, ord(nation[0])])
    homes = []
    for _ in range(n):
        rent = float(np.round(r.uniform(2_000, 40_000), 2))
        pay = float(np.round(r.uniform(10_000, 45_000), 2))
        relief = float(np.round(r.uniform(500, 14_000), 2))
        homes.append((nation, [[dict(
            employment_income=pay,
            employee_pension_contributions=float(np.round(pay * r.uniform(0.02, 0.5), 2)),
            property_income=rent,
            property_finance_costs=float(np.round(rent * r.uniform(0.3, 1.2), 2)),
            other_tax_credits=relief,
            community_investment_tax_relief=relief,
        )]]))
    return homes


@pytest.mark.parametrize("year", [2024, 2025, 2026, 2027, 2028, 2030])
def test_gate(year):
    lines = []
    for nation in "EWSN":
        homes = draw(year, nation, 1_500, 7)
        sim = build(year, homes)
        got = np.asarray(sim.calculate(PAY, year), dtype=float)
        want, _, _ = law(sim, year, homes)
        sim = build(year, homes)
        formula = next(iter(sim.tax_benefit_system.variables[PAY].formulas.values()))
        scope = getattr(formula, "__func__", formula).__globals__
        held, scope["EXCLUDED_REDUCTIONS"] = scope["EXCLUDED_REDUCTIONS"], ()
        try:
            opened = np.asarray(sim.calculate(PAY, year), dtype=float)
        finally:
            scope["EXCLUDED_REDUCTIONS"] = held
        miss = opened - got
        i = int(np.argmax(miss))
        lines.append(f"{year}{nation} paid {(got > 0).sum()} due {(want > 0.05).sum()} above law {(got > want + 0.05).sum()} below {(got < want - 0.05).sum()} | open: differ {(np.abs(miss) > 0.005).sum()} most {miss.max():.2f} above law {(opened > want + 0.05).sum()} below {(opened < want - 0.05).sum()} | {got[i]:.2f} open {opened[i]:.2f} law {want[i]:.2f} {homes[i][1][0][0]}")
    pytest.fail("\n".join(x[:600] for x in lines), pytrace=False)
