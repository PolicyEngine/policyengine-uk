"""Throwaway: how deep the calculation goes with costs entered in the tax credit years."""
import collections
import sys
import numpy as np
import pytest
from policyengine_uk.tests.test_listing_order import households, simulate


def tables_for(year):
    tables = households(year + 5, 400, False)
    rng = np.random.default_rng(year)
    for unit in tables["benunit"].values():
        ages = [tables["person"][m]["age"] for m in unit["members"]]
        if max(ages) >= 66 or rng.random() < 0.05:
            unit["pension_credit_eligible_housing_costs"] = float(rng.choice([300, 2_000, 7_800, 20_000]))
    return tables


@pytest.mark.parametrize("limit", [0, 20_000])
@pytest.mark.parametrize("name", ["housing_costs_minimum_guarantee_addition", "household_net_income"])
@pytest.mark.parametrize("year", [2015, 2017])
def test_depth(year, name, limit):
    tables = tables_for(year)
    if limit:
        sys.setrecursionlimit(limit)
    sim = simulate(tables, year)
    deepest = [0]
    try:
        value = np.asarray(sim.calculate(name, year), float)
        out = f"OK {np.nansum(value):.2f}"
    except Exception as e:
        out = f"{type(e).__name__}"
        c = e
        while c.__cause__ or c.__context__:
            c = c.__cause__ or c.__context__
        files, order, n = collections.Counter(), [], 0
        tb = c.__traceback__
        for err in (e, c):
            tb = err.__traceback__
            while tb:
                n += 1
                f = tb.tb_frame.f_code
                if f.co_name == "formula" or "formula" in f.co_name:
                    base = f.co_filename.split("/")[-1][:-3]
                    files[base] += 1
                    order.append(base)
                tb = tb.tb_next
        out += f" frames {n} limit {sys.getrecursionlimit()} pc addition {files['housing_costs_minimum_guarantee_addition']} most {files.most_common(6)} order {' > '.join(order[:70])}"
    raise AssertionError(f"DEPTH {year} {name} limit {limit}: {out}")
