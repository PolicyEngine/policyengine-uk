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



@pytest.mark.parametrize("year", [2015, 2017, 2019, 2021, 2024, 2026])
def test_least(year):
    out = []
    for costs in (False, True):
        tables = tables_for(year, costs)
        for limit in (500, 600, 700, 800, 900, 1000, 1100, 1200, 1300, 1400, 1600, 2000):
            sys.setrecursionlimit(limit)
            try:
                simulate(tables, year).calculate("household_net_income", year)
                break
            except Exception:
                continue
        out.append(limit)
    sys.setrecursionlimit(1000)
    raise AssertionError(f"LEAST {year} without costs {out[0]} with {out[1]}")


def test_chain():
    sim = simulate(tables_for(2015), 2015)
    try:
        sim.calculate("household_net_income", 2015)
    except Exception as e:
        order = []
        tb = e.__traceback__
        while tb:
            f = tb.tb_frame
            if f.f_code.co_name == "calculate" and "variable_name" in f.f_locals:
                name = f.f_locals["variable_name"]
                if not order or order[-1] != name:
                    order.append(name)
            tb = tb.tb_next
        text = " > ".join(order)
        raise AssertionError("CHAIN\n" + "\n".join("CH " + text[i : i + 300] for i in range(0, len(text), 300)))
