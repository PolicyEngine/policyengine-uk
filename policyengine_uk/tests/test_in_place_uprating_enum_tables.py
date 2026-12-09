"""In-place uprating changes the tables of a dataset whose enums are encoded.

A Simulation stores each enum column of its dataset as int16 codes and lists
the column in ``_enum_columns`` (``_pre_encode_enum_columns``). The
``person``, ``benunit`` and ``household`` properties of such a dataset return
decoded copies. ``apply_uprating(..., copy=False)`` and
``apply_single_year_uprating`` change their dataset in place, and they write
through those properties.

Invariant: uprating an encoded dataset in place gives the tables that
uprating a decoded copy of it gives, and the result loads like that copy,
whichever years kept their codes. A reform applied before data load that
reorders an enum's members changes neither how its baseline nor how a later
current-law Simulation reads a partly uprated dataset. Uprating
``Simulation.dataset`` in place leaves the dataset that Simulation caches for
an ``hf://`` or ``gs://`` source as current law's projection (invariant 1 of
``test_uprating_inputs_reach_data.py``): a later Simulation from that source
loads what the first one did.

All datasets here are MOCK data: one synthetic household, not survey records.
"""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.reforms import Reform

import policyengine_uk.simulation as simulation_module
from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import (
    apply_single_year_uprating,
    apply_uprating,
)
from policyengine_uk.model_api import YEAR, Enum, Household, Variable
from policyengine_uk.utils.scenario import Scenario

TABLES = ("person", "benunit", "household")
ENUM_COLUMNS = {"marital_status", "region", "tenure_type"}
PLACEHOLDER_EARNINGS = 1_234.0
AVERAGE_EARNINGS = "gov.economic_assumptions.yoy_growth.obr.average_earnings"
HF_URL = "hf://mock/mock/mock_frs_2025_26.h5"
GCS_URL = "gs://mock/mock_frs_2025_26.h5"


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


class ReorderedTenure(Enum):
    """MOCK: tenure_type's members in another order."""

    OWNED_OUTRIGHT = "Owned outright"
    OWNED_WITH_MORTGAGE = "Owned with a mortgage"
    RENT_FROM_COUNCIL = "Rented from Council"
    RENT_FROM_HA = "Rented from a Housing Association"
    RENT_PRIVATELY = "Rented privately"


class tenure_type(Variable):
    value_type = Enum
    possible_values = ReorderedTenure
    default_value = ReorderedTenure.RENT_PRIVATELY
    entity = Household
    label = "Tenure type of the household"
    definition_period = YEAR


class reorder_tenure(Reform):
    """A MOCK structural reform that changes no parameter."""

    def apply(self):
        self.update_variable(tenure_type)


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


def test_reload_after_single_year_in_place_uprating_loads_like_a_decoded_copy():
    dataset = encoded_dataset()
    apply_single_year_uprating(dataset[2025], dataset[2024], parameters, base_year=2024)
    # The premise: the uprated year holds names and the other year codes.
    assert ENUM_COLUMNS.isdisjoint(dataset[2025]._enum_columns)
    assert ENUM_COLUMNS <= set(dataset[2024]._enum_columns)
    expected = dataset.copy()

    reloaded = Simulation(dataset=dataset)

    # Loading keeps every name and amount, and reads them as loading a
    # decoded copy does: net income reads the region, tenure and marital
    # status as well as amounts.
    for year in dataset.years:
        assert_same_tables(reloaded.dataset[year], expected[year])
    reference = Simulation(dataset=expected)
    for variable in ("employment_income", "rent", "household_net_income"):
        np.testing.assert_array_equal(
            reloaded.calculate(variable, 2025), reference.calculate(variable, 2025)
        )


def test_a_reform_reordering_an_enum_leaves_current_law_reading_its_own_order():
    dataset = encoded_dataset()
    apply_single_year_uprating(dataset[2025], dataset[2024], parameters, base_year=2024)
    # The premise: the uprated year holds names and the other year codes.
    assert ENUM_COLUMNS.isdisjoint(dataset[2025]._enum_columns)
    assert ENUM_COLUMNS <= set(dataset[2024]._enum_columns)
    before_load = Scenario.from_reform(reorder_tenure).model_copy(
        update={"applied_before_data_load": True}
    )

    reformed = Simulation(dataset=dataset, scenario=before_load)

    # 2024 holds current law's codes, which the reform reads in its own
    # order, as on main; this test leaves that year out.
    for label, simulation in (
        ("reform", reformed),
        ("baseline", reformed.baseline),
        ("reload", Simulation(dataset=reformed.dataset)),
    ):
        tenure = str(simulation.calculate("tenure_type", 2025)[0])
        assert tenure == "RENT_PRIVATELY", (label, tenure)
    assert ENUM_COLUMNS.isdisjoint(dataset[2025]._enum_columns)


@pytest.fixture(scope="module")
def mock_file(tmp_path_factory):
    path = tmp_path_factory.mktemp("mock") / "mock_frs_2025_26.h5"
    mock_year(2025, 25_000.0).save(str(path))
    return str(path)


@pytest.fixture(scope="module")
def faster_earnings(mock_file):
    """Current law's parameters with 20% earnings growth into 2027."""
    scenario = Scenario(
        parameter_changes={AVERAGE_EARNINGS: {"year:2027-01-01:1": 0.2}},
        applied_before_data_load=True,
    )
    # A local file with a scenario applied before data load: this
    # Simulation neither reads nor writes the URL dataset cache.
    return Simulation(
        dataset=mock_file, scenario=scenario
    ).tax_benefit_system.parameters


def uprate_every_year(dataset, growth):
    apply_uprating(dataset, growth, copy=False)


def uprate_2027(dataset, growth):
    apply_single_year_uprating(dataset[2027], dataset[2026], growth, base_year=2025)


def earnings_2027(dataset):
    return dataset[2027].person["employment_income"].iloc[0]


@pytest.mark.parametrize(
    "uprate",
    [uprate_every_year, uprate_2027],
    ids=["apply_uprating", "apply_single_year_uprating"],
)
@pytest.mark.parametrize("url", [HF_URL, GCS_URL], ids=["hf", "gs"])
def test_in_place_uprating_of_a_cached_dataset_leaves_later_loads_current_law(
    monkeypatch, mock_file, faster_earnings, url, uprate
):
    monkeypatch.setattr(simulation_module, "_url_dataset_cache", {})
    monkeypatch.setattr(
        simulation_module, "download_huggingface_dataset", lambda **_: mock_file
    )
    monkeypatch.setattr(
        simulation_module, "materialize_gcs_dataset_url", lambda source: mock_file
    )
    dataset = Simulation(dataset=url).dataset
    # The premise: Simulation.dataset is the cached dataset, and encoded.
    cache = simulation_module._url_dataset_cache
    assert any(cached is dataset for cached in cache.values())
    assert ENUM_COLUMNS <= set(dataset[2027]._enum_columns)
    current_law = dataset.copy()
    expected = dataset.copy()
    uprate(expected, faster_earnings)
    # The premise: the faster growth moves 2027 earnings.
    assert earnings_2027(expected) != earnings_2027(current_law)

    uprate(dataset, faster_earnings)

    # The caller's dataset changes as a decoded copy does.
    for year in current_law.years:
        assert_same_tables(dataset[year], expected[year])
    # A later Simulation from the source loads current law's projection.
    later = Simulation(dataset=url).dataset
    assert earnings_2027(later) == earnings_2027(current_law), (
        "the cached dataset kept the in-place uprating"
    )
    for year in current_law.years:
        assert_same_tables(later[year], current_law[year])
