"""Throwaway timing; not for the pull request."""

import importlib
import statistics
import time

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.utils import pip as util

N = 100_000


def build(kind):
    ids = np.arange(N)
    rng = np.random.default_rng(0)
    person = pd.DataFrame(
        {
            "person_id": ids,
            "person_benunit_id": ids,
            "person_household_id": ids,
            "age": 40,
        }
    )
    if kind == "category":
        person["pip_dl_category"] = rng.choice(["NONE", "STANDARD", "ENHANCED"], N)
        person["pip_m_category"] = rng.choice(["NONE", "STANDARD", "ENHANCED"], N)
    else:
        person["pip_dl_points"] = rng.integers(-1, 20, N)
        person["pip_m_points"] = rng.integers(-1, 20, N)
    return Simulation(
        dataset=UKSingleYearDataset(
            person=person,
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "region": rng.choice(["LONDON", "SCOTLAND"], N),
                    "household_weight": 1.0,
                    "tenure_type": "OWNED_OUTRIGHT",
                    "rent": 0.0,
                    "council_tax": 0.0,
                }
            ),
            fiscal_year=2025,
        )
    )


def run(simulation):
    clone = simulation.clone()
    for year in range(2025, 2030):
        clone.calculate("uses_adp", year)
    start = time.perf_counter()
    for year in range(2025, 2030):
        for name in ("pip", "adp_daily_living", "adp_mobility"):
            clone.calculate(name, year)
    return (time.perf_counter() - start) * 1000


@pytest.mark.parametrize("kind", ["category", "points"])
def test_timing(kind, monkeypatch):
    simulation = build(kind)
    new, old = [], []
    for _ in range(15):
        new.append(run(simulation))
        with monkeypatch.context() as patch:
            patch.setattr(util, "may_have_activity_points", lambda *a: False)
            old.append(run(simulation))
    raise AssertionError(
        f"TIMING {kind} new {statistics.median(new):.2f} main-path {statistics.median(old):.2f} ms"
    )


def test_rebuilt_from_the_snapshot():
    for region, name in (("LONDON", "pip_dl"), ("SCOTLAND", "adp_daily_living")):
        simulation = Simulation(
            situation={
                "people": {
                    "a": {
                        "age": {"2026": 40},
                        "pip_dl_communicating_verbally": {"2026": "E"},
                    },
                    "b": {"age": {"2026": 40}, "pip_dl_category": {"2026": "STANDARD"}},
                    "c": {
                        "age": {"2026": 40},
                        "pip_dl_points": {"2026": 0},
                        "pip_dl_preparing_food": {"2026": "F"},
                    },
                },
                "households": {
                    "h": {"members": ["a", "b", "c"], "region": {"2026": region}}
                },
            }
        )
        rebuilt = Simulation(
            dataset=UKSingleYearDataset.from_simulation(simulation, 2026)
        )
        for year in (2026, 2027, 2028):
            one = simulation.calculate(name, year).tolist()
            two = np.asarray(rebuilt.calculate(name, year)).tolist()
            assert one == two, (region, year)
            assert one[0] > one[1] > one[2] == 0, (region, year, one)
