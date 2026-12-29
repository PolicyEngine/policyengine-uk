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

Each year grows from the year before by index label. ``apply_uprating``
first puts every year's rows in the first year's order under the first year's
labels (``align_years``), so every row it grows has its row in the year
before. A direct ``apply_single_year_uprating`` call aligns nothing: it
refuses a year whose rows the year before cannot supply by label before it
changes anything, encoded or not. A year whose rows it can supply still grows
by label, but a writer that writes by position can fail or take other rows'
values where a table's rows differ in order or number from the year before's
(see ``test_uprating_grows_rows_the_year_before_supplies_by_label``).

All datasets here are MOCK data: one or two synthetic households, not survey
records.
"""

import copy
import re

import numpy as np
import pandas as pd
import pytest
from policyengine_core.reforms import Reform

import policyengine_uk.simulation as simulation_module
from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.entity_contract import (
    UKDatasetContractError,
    align_years,
)
from policyengine_uk.data.economic_assumptions import (
    GDP_PER_HEAD_GROWTH,
    apply_single_year_uprating,
    apply_uprating,
    growth_rate,
    household_weight_growth_path,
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
        held = [ENUM_COLUMNS & set(table.columns) for table in single.tables]
        assert set().union(*held) == ENUM_COLUMNS, year
        for table, columns in zip(single.tables, held):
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


# Index labels. Each grown column of a year is the previous year's column,
# which pandas aligns to the year's table by index label.
ID_COLUMNS = {
    "person": ["person_id", "person_benunit_id", "person_household_id"],
    "benunit": ["benunit_id"],
    "household": ["household_id"],
}
# In each table, an amount the uprating grows by label, and its growth series.
GROWN_BY_LABEL = {
    "person": ("employment_income", AVERAGE_EARNINGS),
    "benunit": ("benunit_reported_capital", GDP_PER_HEAD_GROWTH),
    "household": ("household_weight", household_weight_growth_path()),
}
AMOUNTS = (
    "employment_income",
    "benunit_reported_capital",
    "household_weight",
    "council_tax",
    "rent",
)


def mock_two_household_year(year: int, employment_income: float):
    """MOCK data: mock_year's household and a second with twice its amounts.

    The benefit unit stores reported capital, so every table holds an amount
    grown by label, and the two rows' amounts differ, so a value taken from
    the other row shows.
    """
    single = mock_year(year, employment_income)
    tables = {}
    for name in TABLES:
        first = getattr(single, name)
        if name == "benunit":
            first = first.assign(benunit_reported_capital=3_000.0)
        second = first.copy()
        second[ID_COLUMNS[name]] = 2
        for column in set(AMOUNTS) & set(second.columns):
            second[column] = second[column] * 2
        tables[name] = pd.concat([first, second], ignore_index=True)
    return UKSingleYearDataset(**tables, fiscal_year=year)


def two_household_years(*years: int, encoded: bool) -> UKMultiYearDataset:
    """MOCK years of two households, as a Simulation encodes them or as given.

    The first year starts from 25,000 earnings and later years from the
    placeholder. Unencoded years hold enum names and no ``_enum_columns``.
    """
    first, *later = years
    source = UKMultiYearDataset(
        datasets=[mock_two_household_year(first, 25_000.0)]
        + [mock_two_household_year(year, PLACEHOLDER_EARNINGS) for year in later]
    )
    if not encoded:
        assert not any(source[year]._enum_columns for year in source.years)
        return source
    dataset = Simulation(dataset=source).dataset
    for year in dataset.years:
        # The premise: the person and household tables hold codes.
        assert ENUM_COLUMNS <= set(dataset[year]._enum_columns)
    return dataset


def stored(single: UKSingleYearDataset, table: str) -> pd.DataFrame:
    """The table as the year stores it: an encoded year's codes stay codes."""
    return getattr(single, f"_{table}")


def relabel(single: UKSingleYearDataset, table: str, labels: list) -> None:
    """Give the stored table these index labels, its rows as they are."""
    # The setter stores the frame as given and refreshes single.tables.
    setattr(single, table, stored(single, table).set_axis(pd.Index(labels)))


def break_labels(current, previous, table: str, fault: str) -> None:
    """Leave ``previous`` unable to supply ``current``'s ``table`` by label."""
    if fault == "missing_label":
        # The second row of the current year takes a label the previous
        # year's table lacks.
        relabel(current, table, [0, 2])
    else:
        # The previous year's two rows share a label.
        relabel(previous, table, [0, 0])


def refusal(table: str, current: int, previous: int, fault: str) -> str:
    """The match for exactly the refusal of ``fault`` in ``table``."""
    reason = {
        "missing_label": f"1 of its 2 index labels is not in {previous}'s index",
        "repeated_labels": (
            f"{previous}'s index repeats labels and differs from {current}'s"
        ),
    }[fault]
    message = (
        f"The {table} table of {current} cannot be uprated from the {table} "
        f"table of {previous}: {reason}. Uprating grows each row from the row "
        "with its label in the year before."
    )
    # \Z rather than $: a mismatch then reports "Regex pattern did not match".
    return f"^{re.escape(message)}\\Z"


def snapshot(dataset: UKMultiYearDataset) -> dict:
    """Copies of each year's stored tables and ``_enum_columns``."""
    return {
        year: (
            {name: stored(dataset[year], name).copy() for name in TABLES},
            copy.deepcopy(dataset[year]._enum_columns),
        )
        for year in dataset.years
    }


def assert_unchanged(dataset: UKMultiYearDataset, before: dict) -> None:
    for year, (tables, enum_columns) in before.items():
        for name, table in tables.items():
            pd.testing.assert_frame_equal(
                stored(dataset[year], name), table, check_exact=True
            )
        assert dataset[year]._enum_columns == enum_columns, year


def assert_still_cached(dataset: UKMultiYearDataset) -> None:
    cache = simulation_module._url_dataset_cache
    assert list(cache) == [HF_URL] and cache[HF_URL] is dataset


@pytest.mark.parametrize("encoding", ["encoded", "unencoded"])
@pytest.mark.parametrize("table", TABLES)
@pytest.mark.parametrize("fault", ["missing_label", "repeated_labels"])
def test_single_year_uprating_refuses_rows_the_year_before_cannot_supply(
    monkeypatch, fault, table, encoding
):
    """A direct call is refused before it changes either year.

    At 79b0bd036a every case raises a ValueError other than the refusal, so
    the match fails, and only after it has changed the dataset or released
    its URL cache entry: a missing label leaves its row's grown amount NaN
    and validate() raises "Column '...' contains NaN values."; repeated
    labels make pandas raise "cannot reindex on an axis with duplicate
    labels" at the table's first grown column (for the unencoded person
    table, the first write, after the release alone). After the fix the
    refusal names the table and both years, and both years' stored tables
    and ``_enum_columns`` and the URL cache entry holding them are as they
    were.
    """
    dataset = two_household_years(2024, 2025, encoded=encoding == "encoded")
    previous, current = dataset[2024], dataset[2025]
    break_labels(current, previous, table, fault)
    monkeypatch.setattr(simulation_module, "_url_dataset_cache", {HF_URL: dataset})
    before = snapshot(dataset)

    with pytest.raises(ValueError, match=refusal(table, 2025, 2024, fault)):
        apply_single_year_uprating(current, previous, parameters, base_year=2024)

    assert_unchanged(dataset, before)
    assert_still_cached(dataset)


@pytest.mark.parametrize("table", TABLES)
def test_in_place_uprating_aligns_a_last_year_relabelled_from_the_year_before(
    monkeypatch, table
):
    """apply_uprating(copy=False) aligns every year before it grows any.

    The last year's table holds a label the year before lacks, over the same
    records. At 79b0bd036a the call decodes every year and uprates 2025, then
    raises "contains NaN values" in 2026. apply_uprating now gives every year
    the first year's labels first (``align_years``), so it uprates the
    dataset as it uprates the unrelabelled one, and the dataset leaves the
    URL cache.
    """
    expected = apply_uprating(
        two_household_years(2024, 2025, 2026, encoded=True), parameters, copy=True
    )
    dataset = two_household_years(2024, 2025, 2026, encoded=True)
    break_labels(dataset[2026], dataset[2025], table, "missing_label")
    monkeypatch.setattr(simulation_module, "_url_dataset_cache", {HF_URL: dataset})

    result = apply_uprating(dataset, parameters, copy=False)

    assert result is dataset
    for year in dataset.years:
        assert_same_tables(result[year], expected[year])
    assert simulation_module._url_dataset_cache == {}


def relabel_every_table(single: UKSingleYearDataset, label: int) -> None:
    for name in TABLES:
        relabel(single, name, [label])


def test_in_place_uprating_aligns_years_whose_every_table_has_other_labels(
    monkeypatch,
):
    """Review C1's fixture: the same household, other index labels each year.

    The encoded one-household dataset keeps its ids and row order in both
    years, but every 2024 table has the index label 101 and every 2025 table
    202 (review 6270447858 at 79b0bd036a). At 79b0bd036a
    ``apply_uprating(copy=False)`` stores the 2024 values by label, which
    leaves NaN in 2025, and validate() raises "Column 'employment_income'
    contains NaN values." apply_uprating now gives 2025 the 2024 labels first
    (``align_years``), so it uprates 2025 into a dataset that loads like the
    unrelabelled dataset uprated (C1's expected result).
    """
    expected = apply_uprating(encoded_dataset(), parameters, copy=True)
    dataset = encoded_dataset()
    relabel_every_table(dataset[2024], 101)
    relabel_every_table(dataset[2025], 202)
    monkeypatch.setattr(simulation_module, "_url_dataset_cache", {HF_URL: dataset})

    result = apply_uprating(dataset, parameters, copy=False)

    assert result is dataset
    assert result[2025].person.index.tolist() == [101]
    assert result[2025].person["employment_income"].iloc[0] > 25_000.0
    assert simulation_module._url_dataset_cache == {}
    reloaded = Simulation(dataset=result)
    reference = Simulation(dataset=expected)
    for variable in ("employment_income", "rent", "household_net_income"):
        np.testing.assert_array_equal(
            reloaded.calculate(variable, 2025), reference.calculate(variable, 2025)
        )


def test_in_place_uprating_aligns_a_relabelled_person_table(monkeypatch):
    """The internal review's round-1 reproducer: only 2025's person index
    changes, to ``[99]``.

    At 79b0bd036a ``apply_uprating(copy=False)`` stores the 2024 earnings by
    label, which leaves NaN at 99, and validate() raises "Column
    'employment_income' contains NaN values." after writing. apply_uprating
    now gives 2025 the 2024 labels first (``align_years``), so it uprates
    the dataset as it uprates the unrelabelled one.
    """
    expected = apply_uprating(encoded_dataset(), parameters, copy=True)
    dataset = encoded_dataset()
    relabel(dataset[2025], "person", [99])
    monkeypatch.setattr(simulation_module, "_url_dataset_cache", {})

    result = apply_uprating(dataset, parameters, copy=False)

    assert result is dataset
    for year in dataset.years:
        assert_same_tables(result[year], expected[year])
    Simulation(dataset=result).calculate("household_net_income", 2025)


def test_in_place_uprating_refused_by_align_years_leaves_the_dataset_as_it_was(
    monkeypatch,
):
    """A refusal from ``align_years`` leaves the dataset and its cache entry.

    2025 holds person 3 in place of person 2, so ``align_years`` raises
    ``UKDatasetContractError``. ``apply_uprating(copy=False)`` calls it
    before it releases the dataset from the URL cache or decodes any year,
    so both years' stored tables and ``_enum_columns`` and the cache entry
    stay as they were. Were the decoding to run first, the refusal would
    leave both years decoded and the cache entry gone.
    """
    dataset = two_household_years(2024, 2025, encoded=True)
    person = stored(dataset[2025], "person").copy()
    person["person_id"] = [1, 3]
    dataset[2025].person = person
    monkeypatch.setattr(simulation_module, "_url_dataset_cache", {HF_URL: dataset})
    before = snapshot(dataset)

    with pytest.raises(
        UKDatasetContractError,
        match=r"^person_id in 2025 holds other people than in 2024: ",
    ):
        apply_uprating(dataset, parameters, copy=False)

    assert_unchanged(dataset, before)
    assert_still_cached(dataset)


def test_in_place_uprating_of_a_copied_year_leaves_the_original_year_encoded(
    monkeypatch,
):
    """A year copied with its mapping shared keeps the original's codes readable.

    ``align_years`` without ``in_place`` gives each year it relabels a
    shallow copy of the caller's year, which shares the caller's
    ``_enum_columns`` dict. ``Simulation.dataset`` holds such copies when it
    was built from an encoded dataset whose years ``align_years`` changed.
    Here it relabels 2025 and returns 2024's year object itself. In-place uprating
    decodes the copy's tables and drops those columns from its mapping. It
    must not drop them from the shared dict: the original 2025 tables still
    hold codes, and without the mapping its ``person`` and ``household``
    properties would return codes, not names.
    """
    original = encoded_dataset()
    relabel_every_table(original[2025], 202)
    aligned = align_years(original)
    # The premise: 2025 is a shallow copy sharing the original's mapping,
    # and 2024 is the original's own year object.
    assert aligned[2025] is not original[2025]
    assert aligned[2025]._enum_columns is original[2025]._enum_columns
    assert aligned[2024] is original[2024]
    monkeypatch.setattr(simulation_module, "_url_dataset_cache", {})

    apply_uprating(aligned, parameters, copy=False)

    # The copied 2025 holds names and no longer lists them.
    assert not set(aligned[2025]._enum_columns) & ENUM_COLUMNS
    # The original 2025 keeps its codes and the mapping that decodes them.
    assert ENUM_COLUMNS <= set(original[2025]._enum_columns)
    for name in ("person", "household"):
        table = stored(original[2025], name)
        for column in ENUM_COLUMNS & set(table.columns):
            assert table[column].dtype.kind in "iu", (name, column)
    assert original[2025].household["region"].iloc[0] == "SCOTLAND"
    # 2024 is shared, so uprating in place decoded the original's 2024 too.
    assert not set(original[2024]._enum_columns) & ENUM_COLUMNS
    assert original[2024].household["region"].iloc[0] == "SCOTLAND"


def test_single_year_uprating_refuses_years_whose_every_table_has_other_labels(
    monkeypatch,
):
    """Review C1's fixture, called directly for 2025.

    A direct ``apply_single_year_uprating`` call aligns nothing. At
    79b0bd036a it stores the 2024 values by label, which leaves NaN in 2025,
    and validate() raises "Column 'employment_income' contains NaN values."
    (review 6270447858). It now refuses before any write, naming the person
    table, the first the check reads, and both years' stored tables and
    ``_enum_columns`` and the URL cache entry are as they were.
    """
    dataset = encoded_dataset()
    relabel_every_table(dataset[2024], 101)
    relabel_every_table(dataset[2025], 202)
    monkeypatch.setattr(simulation_module, "_url_dataset_cache", {HF_URL: dataset})
    before = snapshot(dataset)
    message = (
        "The person table of 2025 cannot be uprated from the person table of "
        "2024: 1 of its 1 index labels is not in 2024's index. Uprating grows "
        "each row from the row with its label in the year before."
    )

    with pytest.raises(ValueError, match=f"^{re.escape(message)}\\Z"):
        apply_single_year_uprating(
            dataset[2025], dataset[2024], parameters, base_year=2024
        )

    assert_unchanged(dataset, before)
    assert_still_cached(dataset)


# Rows the previous year supplies by label: both years' tables carry these
# index labels, and one table of the current year may hold its rows in the
# other order or one of them, each row keeping its label.
SUPPLIED_CASES = {
    "same_labels": ([10, 20], None),
    # Both years' tables repeat one label, as pd.concat of two one-row tables
    # without ignore_index leaves them. Equal indexes align by position.
    "same_repeated_labels": ([0, 0], None),
    "person_reordered": ([10, 20], ("person", [1, 0])),
    "benunit_reordered": ([10, 20], ("benunit", [1, 0])),
    "household_reordered": ([10, 20], ("household", [1, 0])),
    # The table holds the second row alone.
    "person_subset": ([10, 20], ("person", [1])),
    "benunit_subset": ([10, 20], ("benunit", [1])),
}


@pytest.mark.parametrize("encoding", ["encoded", "unencoded"])
@pytest.mark.parametrize("case", list(SUPPLIED_CASES))
def test_uprating_grows_rows_the_year_before_supplies_by_label(case, encoding):
    """Rows the previous year supplies by label still grow, as before.

    Every case passes at 79b0bd036a and after the fix. Each amount grown by
    label is the previous year's at the same label (by position where both
    indexes are equal) times its growth, and an encoded year uprated in place
    gives the tables that uprating a decoded copy gives.

    A subset of the household table is left out: uprate_rent,
    uprate_council_tax, uprate_water_and_sewerage_charges, uprate_energy and
    uprate_residential_property write household amounts by position, so a
    shorter household table can fail part way through (rent raises a length
    error) or take other rows' values, with or without the check. For the
    same reason the reordered household table's rent comes from the other
    row, as before. The person table here holds neither column written to it
    by position: council_tax_benefit_reported (uprate_council_tax) and, in a
    legacy_gross dataset, savings_interest_income. A person table holding
    either takes other people's values for it when its rows are reordered,
    and can fail part way through when it holds fewer rows.
    """
    labels, cut = SUPPLIED_CASES[case]
    dataset = two_household_years(2024, 2025, encoded=encoding == "encoded")
    previous, current = dataset[2024], dataset[2025]
    for single in (previous, current):
        for name in TABLES:
            relabel(single, name, labels)
    if cut is not None:
        name, rows = cut
        setattr(current, name, stored(current, name).iloc[rows])
    expected = current.copy()
    apply_single_year_uprating(expected, previous, parameters, base_year=2024)

    apply_single_year_uprating(current, previous, parameters, base_year=2024)

    assert_same_tables(current, expected)
    for name, (column, series) in GROWN_BY_LABEL.items():
        grown = getattr(current, name)[column]
        factor = 1 + growth_rate(parameters, series, current.time_period)
        source = getattr(previous, name)[column].reindex(grown.index)
        np.testing.assert_array_equal(grown.to_numpy(), (source * factor).to_numpy())
