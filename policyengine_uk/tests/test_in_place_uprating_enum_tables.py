"""In-place uprating changes the tables of a dataset whose enums are encoded.

A Simulation stores each enum column of its dataset as int16 codes and lists
the column in ``_enum_columns`` (``_pre_encode_enum_columns``). The
``person``, ``benunit`` and ``household`` properties of such a dataset return
decoded copies. ``apply_uprating(..., copy=False)`` and
``apply_single_year_uprating`` change their dataset in place, and they write
through those properties.

Invariant: uprating an encoded dataset in place gives the tables that
uprating a decoded copy of it gives, and the result loads like that copy.
Loading it encodes every year again, including a year uprated on its own
beside a year that kept its codes.

All datasets here are MOCK data: one synthetic household, not survey records.
"""

import numpy as np
import pandas as pd

from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import (
    apply_single_year_uprating,
    apply_uprating,
)

TABLES = ("person", "benunit", "household")
ENUM_COLUMNS = {"marital_status", "region", "tenure_type"}
PLACEHOLDER_EARNINGS = 1_234.0


def mock_year(year: int, employment_income: float) -> UKSingleYearDataset:
    """MOCK data: one Scottish private renter, with enums in two tables."""
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [35],
                "marital_status": ["SINGLE"],
                "employment_income": [employment_income],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": ["SCOTLAND"],
                "tenure_type": ["RENT_PRIVATELY"],
                "council_tax": [1_500.0],
                "rent": [8_000.0],
            }
        ),
        fiscal_year=year,
    )


def encoded_dataset() -> UKMultiYearDataset:
    """The dataset a Simulation holds; 2025 starts from unprojected amounts."""
    source = UKMultiYearDataset(
        datasets=[mock_year(2024, 25_000.0), mock_year(2025, PLACEHOLDER_EARNINGS)]
    )
    dataset = Simulation(dataset=source).dataset
    for year in dataset.years:
        # The premise: the person and household tables hold codes.
        assert ENUM_COLUMNS <= set(dataset[year]._enum_columns)
    return dataset


def assert_same_tables(actual, expected):
    for table in TABLES:
        pd.testing.assert_frame_equal(
            getattr(actual, table), getattr(expected, table), check_exact=True
        )


def assert_encoded(dataset):
    """Every year lists its enum columns and stores them as codes."""
    for year in dataset.years:
        single = dataset[year]
        assert ENUM_COLUMNS <= set(single._enum_columns), year
        stored = [ENUM_COLUMNS & set(table.columns) for table in single.tables]
        assert set().union(*stored) == ENUM_COLUMNS, year
        for table, columns in zip(single.tables, stored):
            for column in columns:
                assert table[column].dtype.kind in "iu", (year, column)


def test_in_place_uprating_matches_uprating_a_decoded_copy():
    dataset = encoded_dataset()
    expected = apply_uprating(dataset, parameters, copy=True)

    result = apply_uprating(dataset, parameters, copy=False)

    assert result is dataset
    assert expected[2025].person["employment_income"].iloc[0] > 25_000.0
    for year in dataset.years:
        assert_same_tables(result[year], expected[year])

    # The changed dataset still loads, and loads like the copy: net income
    # reads the decoded region, tenure and marital status as well as amounts.
    reloaded = Simulation(dataset=result)
    assert_encoded(reloaded.dataset)
    reference = Simulation(dataset=expected)
    for variable in ("employment_income", "rent", "household_net_income"):
        np.testing.assert_array_equal(
            reloaded.calculate(variable, 2025), reference.calculate(variable, 2025)
        )


def test_in_place_single_year_uprating_matches_uprating_a_decoded_copy():
    dataset = encoded_dataset()
    previous, current = dataset[2024], dataset[2025]
    expected = current.copy()
    apply_single_year_uprating(expected, previous, parameters, base_year=2024)

    apply_single_year_uprating(current, previous, parameters, base_year=2024)

    assert expected.person["employment_income"].iloc[0] > 25_000.0
    assert_same_tables(current, expected)


def test_reload_after_single_year_in_place_uprating_encodes_every_year():
    dataset = encoded_dataset()
    apply_single_year_uprating(dataset[2025], dataset[2024], parameters, base_year=2024)
    # The premise: the uprated year holds names and the other year codes.
    assert ENUM_COLUMNS.isdisjoint(dataset[2025]._enum_columns)
    assert ENUM_COLUMNS <= set(dataset[2024]._enum_columns)
    expected = dataset.copy()

    reloaded = Simulation(dataset=dataset).dataset

    # Loading encodes the uprated year again, beside the year that kept its
    # codes, and keeps every name and amount.
    assert_encoded(reloaded)
    for year in reloaded.years:
        assert_same_tables(reloaded[year], expected[year])
