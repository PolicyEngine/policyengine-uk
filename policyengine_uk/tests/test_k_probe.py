"""Throwaway: totals carried by a dataset inside a simulation."""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.model_api import Scenario
from policyengine_uk.utils.uk_totals import KEYS, components, total_name, uk_totals

YOY = "gov.economic_assumptions.yoy_growth."
IDX = "gov.economic_assumptions.indices."
COLUMNS = [c for k in KEYS for c in components(k)]


def dataset(year, weights=(600.0, 400.0, 0.0), amounts=(100.0, 100.0, 50.0)):
    n = len(weights)
    ids = list(range(1, n + 1))
    hh = pd.DataFrame(
        {
            "household_id": ids,
            "region": ["LONDON", "SCOTLAND", "WALES"][:n],
            "tenure_type": ["OWNED_OUTRIGHT"] * n,
            "council_tax": [0.0] * n,
            "rent": [0.0] * n,
            "household_weight": list(weights),
            **{c: list(amounts) for c in COLUMNS},
        }
    )
    return UKSingleYearDataset(
        person=pd.DataFrame({"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "age": [40] * n}),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=hh.assign(**uk_totals(hh)),
        fiscal_year=year,
    )


REFORMS = {
    "none": {},
    "population": {"ons.population": {"2020-01-01.2030-12-31": 0.03}},
    "cpi": {"obr.consumer_price_index": {"2026-01-01.2027-12-31": 0.1}},
    "gdp mid-year": {"obr.per_capita.gdp": {"2027-07-01.2028-06-30": -0.05}},
}


@pytest.mark.parametrize("name", REFORMS)
@pytest.mark.parametrize("start", [2019, 2020, 2024])
def test_totals_in_a_simulation(start, name):
    sim = Microsimulation(
        dataset=dataset(start),
        scenario=Scenario(parameter_changes={YOY + k: v for k, v in REFORMS[name].items()}),
    )
    for year in [start, start + 1, 2026, 2027, 2028, 2032, 2033, 2036]:
        w = np.asarray(sim.calculate("household_weight", year).values, dtype=float)
        for c in COLUMNS:
            v = np.asarray(sim.calculate(c, year).values, dtype=float)
            t = np.asarray(sim.calculate(total_name(c), year).values, dtype=float)
            assert t == pytest.approx(np.full(3, (v * w).sum()), rel=8e-5), (c, year)
    if start == 2019:
        print("K", name, float(sim.calculate("uk_total_health_consumption", 2020).values[0]), sim.calculate("household_weight", 2020).values)


def test_index_level_reform_reaches_the_weight_only():
    sim = Simulation(
        situation={
            "people": {"a": {"age": {2024: 40}}},
            "households": {
                "h": {
                    "members": ["a"],
                    "household_weight": {2024: 1_000},
                    "health_consumption": {2024: 100},
                    "uk_total_health_consumption": {2024: 100_000},
                }
            },
        },
        scenario=Scenario(parameter_changes={IDX + "ons.population": {"2025-01-01.2026-12-31": 1.5}}),
    )
    print("K", sim.calculate("household_weight", 2025), sim.calculate("health_consumption", 2025), sim.calculate("uk_total_health_consumption", 2025))
    assert sim.calculate("household_weight", 2025)[0] == pytest.approx(1_445.50, abs=0.1)
    assert sim.calculate("uk_total_health_consumption", 2025)[0] == pytest.approx(103_710.83, abs=5)


def test_body_figures():
    s = Simulation(
        situation={
            "people": {"a": {"age": {2020: 40}}},
            "households": {"h": {"members": ["a"], "rail_usage": {2020: 100}}},
        }
    )
    assert s.calculate("rail_usage", 2021)[0] == pytest.approx(254.33, abs=0.005)
    for value, later in [(474_889.23, 500_000.59), (2_000_000, 2_105_756.71)]:
        s = Simulation(
            situation={
                "people": {"a": {"age": {2026: 40}}},
                "households": {"h": {"members": ["a"], "main_residence_value": {2026: value}}},
            }
        )
        assert float(s.calculate("main_residence_value", 2028)[0]) == pytest.approx(later, abs=0.3)
        print("K", float(s.calculate("main_residence_value", 2028)[0]))
