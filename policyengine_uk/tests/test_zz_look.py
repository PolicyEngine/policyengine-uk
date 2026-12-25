import pathlib
import sys

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_child_maintenance_service_rates import (  # noqa: E402
    PREFIX,
    YEAR,
    _income_route,
    _simulation,
    _variable,
)

BARE = {"qualifying_children": 2, "shared_care_nights": 104}


def dataset(facts, **household):
    return Simulation(
        dataset=UKSingleYearDataset(
            person=pd.DataFrame(
                {"person_id": [1], "person_benunit_id": [1], "person_household_id": [1], "age": [35]}
                | {_variable(k): [v] for k, v in facts.items()}
            ),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {"household_id": [1], "household_weight": [1.0], "region": ["LONDON"],
                 "tenure_type": ["OWNED_OUTRIGHT"], "rent": [0.0], "council_tax": [0.0]}
                | {k: [v] for k, v in household.items()}
            ),
            fiscal_year=2026,
        )
    )


def rates(sim):
    return [
        sim.calculate(f"{PREFIX}{name}", YEAR).tolist()[0]
        for name in ("weekly_rate", "weekly_rate_available", "weekly_rate_after_shared_care")
    ]


@pytest.mark.parametrize(
    "code, expected",
    [(-1, [0, True, 0]), (-2, [3.5, True, 0]), (-3, [7, True, 0]), (-5, [0, False, 0])],
)
def test_dataset_codes_count_back(code, expected):
    assert rates(dataset(BARE | {"assessed_route": code})) == expected


@pytest.mark.parametrize("code", [-6, 5, 65540])
def test_dataset_codes_past_the_list(code):
    with pytest.raises(IndexError):
        rates(dataset(BARE | {"assessed_route": code}))


def test_other_lists_do_the_same():
    sim = dataset({}, tenure_type=-1)
    values = sim.tax_benefit_system.variables["tenure_type"].possible_values
    assert list(np.asarray(sim.calculate("tenure_type", YEAR))) == [
        [v.name for v in values][-1]
    ]


@pytest.mark.parametrize("code", [-1, 99])
def test_region_code_is_england(code):
    sim = _simulation(_income_route(156))
    sim.get_holder("country").delete_arrays()
    sim.set_input("region", YEAR, np.array([code]))
    assert list(np.asarray(sim.calculate("country", YEAR))) == ["ENGLAND"]
    assert rates(sim) == [21, True, 15]


def test_entries_that_become_the_nil_route():
    assert rates(_simulation(BARE | {"assessed_route": 4.5})) == [0, True, 0]
    sim = _simulation(BARE)
    sim.set_input(_variable("assessed_route"), YEAR, np.array([65540]))
    assert rates(sim) == [0, True, 0]
