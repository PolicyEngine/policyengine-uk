"""Throwaway: how deep the calculation goes with costs entered in the tax credit years."""
import collections
import sys
import numpy as np
import pytest
from policyengine_uk.tests.test_listing_order import households, simulate


def tables_for(year, costs=True):
    tables = households(year + 5, 150, False)
    rng = np.random.default_rng(year)
    for unit in tables["benunit"].values():
        ages = [tables["person"][m]["age"] for m in unit["members"]]
        if costs and max(ages) >= 66 or costs and rng.random() < 0.05:
            unit["pension_credit_eligible_housing_costs"] = float(rng.choice([300, 2_000, 7_800, 20_000]))
    return tables



ORDERS = {
    "none": (),
    "given": ("uc_individual_earned_income", "working_tax_credit", "pension_credit", "universal_credit_pre_benefit_cap"),
    "earned": ("uc_individual_earned_income",),
    "earned uc": ("uc_individual_earned_income", "universal_credit_pre_benefit_cap"),
    "earned uc pc": ("uc_individual_earned_income", "universal_credit_pre_benefit_cap", "pension_credit"),
    "esa first": ("uc_individual_earned_income", "is_on_income_support", "esa_income", "working_tax_credit", "pension_credit", "universal_credit_pre_benefit_cap"),
    "tax": ("income_tax_pre_charges", "uc_individual_earned_income", "universal_credit_pre_benefit_cap", "is_on_income_support", "working_tax_credit", "pension_credit"),
}




@pytest.mark.parametrize("target", ["household_net_income", "pension_credit", "housing_benefit"])
@pytest.mark.parametrize("year", [2015, 2017, 2019, 2024, 2026])
def test_depth(year, target, monkeypatch):
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    formula = list(system.variables["housing_costs_minimum_guarantee_addition"].formulas.values())[0]
    original = Simulation.calculate
    deepest = [0, ""]

    def calculate(self, name, *args, **kwargs):
        frame, n = sys._getframe(), 0
        while frame:
            frame, n = frame.f_back, n + 1
        if n > deepest[0]:
            deepest[:] = [n, name]
        return original(self, name, *args, **kwargs)

    monkeypatch.setattr(Simulation, "calculate", calculate)
    sys.setrecursionlimit(6000)
    out = []
    for order in ["no costs", *ORDERS]:
        monkeypatch.setitem(formula.__globals__, "INNERMOST_FIRST", ORDERS.get(order, ()))
        deepest[:] = [0, ""]
        sim = simulate(tables_for(year, order != "no costs"), year)
        v = np.nansum(np.asarray(sim.calculate(target, year), float))
        out.append(f"{order} {deepest[0]} ({v:.0f})")
    sys.setrecursionlimit(1000)
    raise AssertionError(f"LEAST {year} {target}: " + ", ".join(out))
