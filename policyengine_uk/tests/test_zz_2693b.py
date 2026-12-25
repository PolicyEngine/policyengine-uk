"""Throwaway look at a few households; not for the pull request."""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation, parameters as P
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import (
    apply_uprating,
    extend_single_year_dataset,
)
from policyengine_uk.data.filter_dataset import filter_dataset
from policyengine_uk.model_api import Reform, Scenario
from policyengine_uk.utils.uk_totals import KEYS, add_uk_totals, components, total_name

COLS = [c for k in KEYS for c in components(k)]
SH = ("shareholding", "consumption_shareholding")
Y = "gov.economic_assumptions.yoy_growth."


def out(lines):
    pytest.fail(
        "\n" + "\n".join("ZZ " + str(line)[:600] for line in lines), pytrace=False
    )


def attempt(f):
    try:
        return f()
    except Exception as e:
        return f"{type(e).__name__}: {str(e)[:200]}"


def data(year, weights=None, n=4, totals=True, **more):
    ids = list(range(1, n + 1))
    regions = ["SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_EAST"]
    hh = pd.DataFrame(
        {
            "household_id": ids,
            "region": [regions[i % 4] for i in range(n)],
            "tenure_type": ["OWNED_OUTRIGHT"] * n,
            "council_tax": [0.0] * n,
            "rent": [0.0] * n,
            **{c: [100.0 * (i + 1) for i in range(n)] for c in COLS},
            **more,
        }
    )
    if weights is not None:
        hh["household_weight"] = list(weights)
    d = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": [40] * n,
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=hh,
        fiscal_year=year,
    )
    return add_uk_totals(d) if totals else d


def share(s, y, v="consumption_shareholding"):
    w = np.asarray(s.calculate("household_weight", y), dtype=float)
    return float((np.asarray(s.calculate(v, y), dtype=float) * w).sum())


YEARS = (2024, 2026, 2032, 2033, 2036)


def test_a_weights_set_in_the_simulation():
    L = []
    for at in (2024, 2032, 2034):
        s = Simulation(dataset=data(2024))
        s.set_input("household_weight", at, [1.0] * 4)
        L.append((at, [round(share(s, y), 5) for y in YEARS]))
    out(L)


def test_b_reforms():
    L = []
    t = "uk_total_health_consumption"

    class neutral_total(Reform):
        def apply(self):
            self.neutralize_variable(t)

    class neutral_column(Reform):
        def apply(self):
            self.neutralize_variable("health_consumption")

    for r in (neutral_total, neutral_column):
        for w in (None, [1.0] * 4):
            s = Simulation(dataset=data(2024, w), reform=r)
            L.append(
                (
                    r.__name__,
                    w,
                    [float(s.calculate(t, y)[0]) for y in YEARS],
                    [round(share(s, y), 5) for y in YEARS],
                )
            )
    both = {
        Y + "ons.population": {"2027-01-01.2050-12-31": 0.05},
        Y + "obr.consumer_price_index": {"2028-01-01.2050-12-31": -0.02},
        Y + "obr.per_capita.gdp": {"2026-01-01.2050-12-31": 0.07},
    }
    for w in (None, [0.0, 2.5, 700.0, 1e6]):
        s = Microsimulation(
            dataset=data(2024, w), scenario=Scenario(parameter_changes=both)
        )
        L.append(
            (
                "reform",
                w,
                [[round(share(s, y, v), 5) for y in YEARS] for v in SH],
                [[round(share(s.baseline, y, v), 5) for y in YEARS] for v in SH],
                [float(s.calculate("household_weight", y).values[3]) for y in YEARS],
            )
        )
    out(L)


def test_c_extract_keeps_its_share():
    L = []
    for w in (None, [10.0, 20.0, 30.0, 40.0]):
        for totals in (True, False):
            sim = Microsimulation(dataset=data(2024, w, totals=totals))
            one = Simulation(dataset=filter_dataset(sim, 3, year=2026))
            for v in SH:
                worst = max(
                    abs(
                        float(np.asarray(sim.calculate(v, y))[2])
                        / float(one.calculate(v, y)[0])
                        - 1
                    )
                    for y in (2026, 2027, 2032, 2033, 2040)
                )
                L.append((w, totals, v, worst))
    out(L)


def test_d_subsample():
    L = []
    for w in (None, [10.0, 20.0, 30.0, 40.0]):
        s = Microsimulation(dataset=data(2024, w))
        s.subsample(3, seed=1)
        L.append(
            (
                w,
                attempt(
                    lambda: [
                        (
                            y,
                            len(s.calculate("household_weight", y)),
                            round(share(s, y), 5),
                        )
                        for y in YEARS
                    ]
                ),
            )
        )
    out(L)


def test_e_years():
    L = []
    late = UKMultiYearDataset(datasets=[data(2024), data(2025, [1.0] * 4)])
    L.append(
        (
            "weights from the second year, projected",
            attempt(
                lambda: float(
                    apply_uprating(late, P)[2025]
                    .household[total_name("health_consumption")]
                    .iloc[0]
                )
            ),
        )
    )
    s = Simulation(dataset=late)
    L.append(
        ("same, loaded", [round(share(s, y), 5) for y in (2024, 2025, 2026, 2033)])
    )
    for start in (2032, 2035):
        for w in (None, [5.0] * 4):
            s = Simulation(dataset=data(start, w))
            L.append(
                (
                    start,
                    w,
                    [
                        round(share(s, y, v), 6)
                        for y in range(start, start + 4)
                        for v in SH
                    ],
                )
            )
    s = Simulation(dataset=data(2024), trace=True)
    L.append(("trace", [round(share(s, y), 6) for y in YEARS]))
    s = Simulation(dataset=data(2024))
    c = s.clone()
    c.set_input("uk_total_health_consumption", 2033, [5_000.0] * 4)
    L.append(
        (
            "total set for 2033",
            [float(c.calculate("uk_total_health_consumption", y)[0]) for y in YEARS],
            [float(s.calculate("uk_total_health_consumption", y)[0]) for y in YEARS],
            float(
                c.calculate("health_consumption", 2036)[0]
                / c.calculate("health_consumption", 2033)[0]
            ),
        )
    )
    x = data(2024, corporate_wealth=[-100.0, 0.0, 100.0, 0.0])
    s = Simulation(dataset=x)
    L.append(
        (
            "sum of zero",
            [float(s.calculate("uk_total_corporate_wealth", y)[0]) for y in YEARS],
        )
    )
    out(L)


def test_f_inputs_the_readme_names():
    names = [
        "water_and_sewerage_charges",
        "housing_service_charges",
        "rail_usage",
    ]
    p = extend_single_year_dataset(data(2023, **{n: [100.0] * 4 for n in names}), P)
    out(
        [
            (n, y, p[y].household[n].round(2).tolist())
            for n in names
            for y in (2024, 2030, 2031, 2032)
        ]
    )
