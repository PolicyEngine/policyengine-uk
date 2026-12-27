"""A March 2026 rateable value changes no firm result before 2026.

``firm_rateable_value_march_2026`` only feeds the 2026 transitional schemes,
which start in 2026-27. Giving it must leave every firm output at 2024 and
2025 unchanged to the last bit, and must not change the types the business
rates code works in. A synthetic table of English, Scottish and Welsh firms
with rateable values is run with and without the column.
"""

import numpy as np
import pandas as pd
import pytest

import policyengine_uk.utils.firm_business_rates as firm_business_rates
from policyengine_uk import Microsimulation
from policyengine_uk.data import UKSingleYearDataset

N_FIRMS = 3_000
SEED = 20261218
YEARS = (2024, 2025)


def firm_table(with_march_2026: bool) -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    n = N_FIRMS
    rateable_value = np.where(
        rng.random(n) < 0.9, rng.uniform(1_000, 900_000, size=n), 0.0
    ).astype(np.float32)
    table = pd.DataFrame(
        {
            "firm_id": np.arange(1, n + 1),
            "firm_weight": rng.uniform(1, 50, size=n),
            "firm_region": rng.choice(
                ["LONDON", "NORTH_WEST", "SOUTH_EAST", "SCOTLAND", "WALES"],
                size=n,
                p=[0.3, 0.25, 0.25, 0.1, 0.1],
            ),
            "firm_employees": rng.integers(0, 80, size=n).astype(float),
            "firm_turnover": rng.uniform(10_000, 5_000_000, size=n),
            "firm_rateable_value": rateable_value,
            # Charitable relief is 80% of the bill, which is where a bill
            # worked out in float64 lands one float32 step away.
            "firm_is_charity": rng.random(n) < 0.3,
        }
    )
    if with_march_2026:
        table["firm_rateable_value_march_2026"] = rateable_value
    return table


def dataset(with_march_2026: bool) -> UKSingleYearDataset:
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [40],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1_000.0],
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
            }
        ),
        firm=firm_table(with_march_2026),
        fiscal_year=2024,
    )


@pytest.fixture(scope="module")
def sims():
    return {given: Microsimulation(dataset=dataset(given)) for given in (False, True)}


def firm_outputs(system) -> list:
    return sorted(
        name
        for name, variable in system.variables.items()
        if variable.entity.key == "firm"
        and (
            len(variable.formulas) > 0
            or getattr(variable, "adds", None)
            or getattr(variable, "subtracts", None)
        )
    )


def as_stored(values) -> np.ndarray:
    if hasattr(values, "decode_to_str"):
        return np.asarray(values.decode_to_str()).astype(str)
    values = np.asarray(values)
    if values.dtype.kind == "f":
        return values.view(np.dtype(f"u{values.dtype.itemsize}"))
    return values


@pytest.mark.parametrize("year", YEARS)
def test_every_firm_output_is_unchanged_by_a_march_2026_value(sims, year):
    without, given = sims[False], sims[True]
    names = firm_outputs(without.tax_benefit_system)
    assert "firm_scotland_small_business_and_charitable_relief" in names
    differ = []
    for name in names:
        a = without.populations["firm"](name, year)
        b = given.populations["firm"](name, year)
        if np.asarray(a).dtype != np.asarray(b).dtype or not np.array_equal(
            as_stored(a), as_stored(b)
        ):
            differ.append(name)
    assert differ == []


@pytest.mark.parametrize("year", (*YEARS, 2026))
def test_transitional_bills_are_float32_with_or_without_a_march_value(
    monkeypatch, year
):
    seen = []
    original = firm_business_rates.transitional_bills

    def recording(firm, period, parameters):
        bills = original(firm, period, parameters)
        seen.append(
            {
                name: np.asarray(getattr(bills, name)).dtype
                for name in firm_business_rates.TransitionalBills.__dataclass_fields__
            }
        )
        return bills

    monkeypatch.setattr(firm_business_rates, "transitional_bills", recording)
    for given in (False, True):
        seen.clear()
        sim = Microsimulation(dataset=dataset(given))
        sim.populations["firm"]("firm_business_rates", year)
        assert seen, "transitional_bills was not called"
        for dtypes in seen:
            assert set(dtypes.values()) == {np.dtype(np.float32)}, (given, dtypes)
