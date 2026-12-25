"""Throwaway: how deep the calculation goes with costs entered in the tax credit years."""
import collections
import sys
import numpy as np
import pytest
from policyengine_uk.tests.test_listing_order import households, simulate


def tables_for(year, costs=True):
    tables = households(year + 5, 400, False)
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


@pytest.mark.parametrize("order", list(ORDERS))
@pytest.mark.parametrize("year", [2015, 2017, 2019])
def test_least(year, order, monkeypatch):
    import inspect
    from policyengine_uk.system import system

    formula = list(system.variables["housing_costs_minimum_guarantee_addition"].formulas.values())[0]
    monkeypatch.setitem(formula.__globals__, "INNERMOST_FIRST", ORDERS[order])
    out = []
    for costs in ((False, True) if order == "none" else (True,)):
        tables = tables_for(year, costs)
        for limit in range(600, 1500, 50):
            sys.setrecursionlimit(limit)
            try:
                v = simulate(tables, year).calculate("household_net_income", year)
                break
            except Exception:
                continue
        out.append((limit, round(float(np.nansum(np.asarray(v, float))), 2)))
    sys.setrecursionlimit(1000)
    raise AssertionError(f"LEAST {year} {order}: {out}")
