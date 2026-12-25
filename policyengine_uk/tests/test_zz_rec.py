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



T = "legacy_means_test_deducted_income_tax"
E = "uc_individual_earned_income"
REST = ("working_tax_credit", "pension_credit", "universal_credit_pre_benefit_cap")
ORDERS = {
    "is": (E, "is_on_income_support", *REST),
    "esa is": (E, "esa_income", "is_on_income_support", *REST),
    "esa first": ("esa_income", E, "is_on_income_support", *REST),
    "esa uc is": (E, "esa_income", "universal_credit_pre_benefit_cap", "is_on_income_support", *REST),
    "esa own uc": (E, "esa_income", "has_own_esa_award", "uc_maximum_amount", "has_uc_award_with_carer_element", "is_on_income_support", *REST),
    "pci": (E, "is_on_income_support", "pension_credit_income", "esa_income", *REST),
    "uc is": (E, "universal_credit_pre_benefit_cap", "is_on_income_support", *REST),
    "tcai": (E, "is_on_income_support", "tax_credits_applicable_income", *REST),
    "pc": (E, "pension_credit", "is_on_income_support", *REST),
    "long": ("allowances", E, "income_support_applicable_income", "esa_income", "uc_maximum_amount", "income_support", "is_WTC_eligible", "tax_credits_applicable_income", *REST),
}


@pytest.mark.parametrize("order", list(ORDERS))
@pytest.mark.parametrize("year", [2015])
def test_depth(year, order):
    import builtins
    from policyengine_uk import Simulation

    builtins.ORDER = ORDERS[order]
    original = Simulation.calculate
    deepest = [0, ""]
    stack = []

    def calculate(self, name, *args, **kwargs):
        frame, n = sys._getframe(), 0
        while frame:
            frame, n = frame.f_back, n + 1
        stack.append(name)
        if n > deepest[0]:
            deepest[:] = [n, list(stack)]
        try:
            return original(self, name, *args, **kwargs)
        finally:
            stack.pop()

    Simulation.calculate = calculate
    sys.setrecursionlimit(6000)
    try:
        sim = simulate(tables_for(year, order != "no costs"), year)
        v = np.nansum(np.asarray(sim.calculate("household_net_income", year), float))
    finally:
        Simulation.calculate = original
        sys.setrecursionlimit(1000)
    chain = deepest[1]
    k = chain.index("housing_costs_minimum_guarantee_addition") if "housing_costs_minimum_guarantee_addition" in chain else -1
    raise AssertionError(f"LEAST {year} {order}: {deepest[0]} sum {v:.0f} levels {len(chain)} addition at {k} next {chain[k + 1 : k + 3]}")
