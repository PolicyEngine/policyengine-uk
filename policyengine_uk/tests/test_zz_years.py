"""Throwaway: the deepest nesting in three years."""
import sys
import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests import test_zz_deep_q3 as homes

NAMES = ["pension_credit_earnings_disregard", "housing_benefit_savings_credit_only_income", "gov_balance", "tv_licence", "income_decile", "household_benefits", "council_tax_reduction"]
CASES = [(2025, "cut", n) for n in NAMES] + [(y, "cut", n) for y in (2023, 2026) for n in NAMES] + [(2025, "rate", NAMES[0])]


@pytest.mark.parametrize("year, reform, variable", CASES)
def test_years(year, reform, variable, monkeypatch):
    here, f = 0, sys._getframe()
    while f: here += 1; f = f.f_back
    peak, original = [0], Simulation.calculate
    frame = sys._getframe

    def spy(self, name, *a, **k):
        try:
            while True:
                frame(peak[0]); peak[0] += 1
        except ValueError:
            pass
        return original(self, name, *a, **k)

    sys.setrecursionlimit(4000)
    monkeypatch.setattr(homes, "Y", year)
    rate = {"gov.hmrc.income_tax.rates.uk[0].rate": {f"{year}-01-01.{year}-12-31": 0.25}}
    sim = homes.build(homes.CUT if reform == "cut" else rate)
    monkeypatch.setattr(Simulation, "calculate", spy)
    out = [round(float(x), 2) for x in sim.calculate(variable, year)]
    pytest.fail(f"YEAR|{year}|{reform}|{variable}|{peak[0] - here}|{out}", pytrace=False)
