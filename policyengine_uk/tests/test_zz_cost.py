"""Throwaway: homes from the listing-order test with costs for the pensioners."""
import numpy as np
import pytest
from policyengine_uk.tests.test_listing_order import households, simulate

ADD, PC = "housing_costs_minimum_guarantee_addition", "pension_credit"


@pytest.mark.parametrize("year", [2015, 2017, 2019, 2021, 2023, 2024, 2026, 2030])
def test_costs(year):
    tables = households(year + 5, 400, False)
    base = simulate(tables, year)
    pc0 = np.asarray(base.calculate(PC, year), float)
    rng = np.random.default_rng(year)
    n = 0
    for unit in tables["benunit"].values():
        ages = [tables["person"][m]["age"] for m in unit["members"]]
        if max(ages) >= 66 or rng.random() < 0.05:
            unit["pension_credit_eligible_housing_costs"] = float(rng.choice([300, 2_000, 7_800, 20_000]))
            n += 1
    sim = simulate(tables, year)
    costs = np.asarray(sim.calculate("pension_credit_eligible_housing_costs", year), float)
    add = np.asarray(sim.calculate(ADD, year), float)
    pc = np.asarray(sim.calculate(PC, year), float)
    net = np.asarray(sim.calculate("household_net_income", year), float)
    order = rng.permutation(len(tables["person"]))
    names = list(tables["person"])
    units = list(tables["benunit"])
    uorder = rng.permutation(len(units))
    other = simulate(
        {
            "person": {names[i]: tables["person"][names[i]] for i in order},
            "benunit": {units[i]: tables["benunit"][units[i]] for i in uorder},
            "household": tables["household"],
        },
        year,
    )
    back = np.argsort(uorder)
    add2 = np.asarray(other.calculate(ADD, year), float)[back]
    # Another order of calculation
    third = simulate(tables, year)
    third.calculate("household_net_income", year)
    add3 = np.asarray(third.calculate(ADD, year), float)
    raise AssertionError(
        f"COSTS {year} families {n} addition below costs {((add < costs - 0.01)).sum()} above rounding {(add > costs + 0.53).sum()} "
        f"negative {(add < 0).sum()} PC falls {(pc < pc0 - 0.01).sum()} PC rises {(pc > pc0 + 0.01).sum()} "
        f"order {(np.abs(add - add2) > 0.02).sum()} first {(np.abs(add - add3) > 0.02).sum()} nan {np.isnan(net).sum()}"
    )
