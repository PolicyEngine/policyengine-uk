"""Throwaway timing for the check of 2823."""

import time

import numpy as np
import pandas as pd
import pytest
from policyengine_core.simulations.current_law_values import (
    export_current_law_values,
)

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset

CHANGE = "employer_ni_fixed_employer_cost_change"
SPAN = "2026-04-06.2100-12-31"
UC = {"gov.dwp.universal_credit.means_test.reduction_rate": {SPAN: 0.5}}
UP = {"gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {SPAN: 0.16}}
N = 60_000


def data(price=30_000):
    rng = np.random.default_rng(1)
    ids = np.arange(1, N + 1)
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": rng.integers(10, 90, N),
                "employment_income": rng.integers(0, 90_000, N),
                "company_car_list_price": np.where(ids % 20 == 0, price, 0),
                "company_car_co2_emissions": 100,
                "pension_contributions_via_salary_sacrifice": rng.integers(0, 4_000, N),
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": 1.0,
                "region": "LONDON",
                "council_tax": 0,
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0,
                "corporate_wealth": 10_000,
            }
        ),
        fiscal_year=2026,
    )


def timed(f):
    t = time.perf_counter()
    out = f()
    return round(time.perf_counter() - t, 2), out


def test_timing():
    lines = []
    d = data()
    for name, reform in (("none", None), ("uc", UC), ("up", UP)):
        for late in (False, True):
            build, s = timed(lambda: Simulation(dataset=d, reform=reform))
            if late:
                s.calculate(CHANGE, 2026)
                price = np.where(np.arange(N) % 10 == 0, 40_000, 0)
                s.set_input("company_car_list_price", 2026, price)
            change, v = timed(lambda: s.calculate(CHANGE, 2026))
            cost, _ = timed(lambda: s.calculate("baseline_employer_cost", 2026))
            net, _ = timed(lambda: s.calculate("household_net_income", 2026))
            mtr, _ = timed(lambda: s.calculate("marginal_tax_rate", 2026))
            lines.append(
                f"{name} late={late} build {build} change {change} cost {cost} net {net} mtr {mtr} moved {int((np.asarray(v) != 0).sum())}"
            )
    current = Simulation(dataset=d)
    copy = current.current_law_simulation()
    for n in ("household_net_income", "ni_class_1a", "ni_class_1_secondary_liable"):
        copy.calculate(n, 2026)
    values = export_current_law_values(copy, 2026)
    for name, reform in (("uc", UC), ("up", UP)):
        for supplied in (False, True):
            s = Simulation(dataset=d, reform=reform)
            if supplied:
                s.supply_current_law_values(values)
            built = s._current_law_source().simulation is not None
            change, v = timed(lambda: s.calculate(CHANGE, 2026))
            after = s._current_law_source().simulation is not None
            net, _ = timed(lambda: s.calculate("household_net_income", 2026))
            end = s._current_law_source().simulation is not None
            lines.append(
                f"supplied={supplied} {name} change {change} net {net} copy before {built} after {after} end {end} sum {np.asarray(v).sum():.1f}"
            )
    pytest.fail("TIMES\n" + "\n".join("LOOK " + x for x in lines))
