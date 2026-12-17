"""Year-keyed firm columns: ``<firm variable>__<YYYY>`` gives the variable's
value from fiscal year YYYY onwards, under the variable's projection rule.
Firm inputs have no uprating, so today that rule carries it forward unchanged.

A 2024-25 firm table is carried unchanged to every later year, so a later
value, such as a rateable value from the 2026 list, needs its own column.
The loader resolves the keyed columns for each year it loads and leaves the
stored table as given. Synthetic firms beside two households: no survey data.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.dataset_schema import firm_table_for_year

YEAR = 2024
# The 2023-list values, carried as the base column and as the 31 March 2026
# value, and the 2026-list values from 2026. Firm 3's bill doubles, so the
# 2026 transitional cap binds.
LIST_2023 = [100_000.0, 100_000.0, 150_000.0]
LIST_2026 = [130_000.0, 90_000.0, 300_000.0]
RATES_VARIABLES = [
    "firm_business_rates",
    "firm_transitional_relief",
    "firm_transitional_relief_supplement",
]


def households(**tables) -> dict:
    return dict(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [30, 50],
                "employment_income": [20_000.0, 60_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [1_000.0, 1_500.0],
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
                "corporate_sector_wealth": [100_000.0, 200_000.0],
            }
        ),
        **tables,
    )


def firm_table(**columns) -> pd.DataFrame:
    firm = {
        "firm_id": [1, 2, 3],
        "firm_weight": [5.0, 7.0, 11.0],
        "firm_region": ["WEST_MIDLANDS"] * 3,
        "firm_rateable_value": LIST_2023,
        "firm_rateable_value_march_2026": LIST_2023,
    }
    firm.update(columns)
    return pd.DataFrame(firm)


def dataset(firm=None, year=YEAR) -> UKSingleYearDataset:
    return UKSingleYearDataset(**households(firm=firm), fiscal_year=year)


def keyed_dataset(**columns) -> UKSingleYearDataset:
    return dataset(firm_table(firm_rateable_value__2026=LIST_2026, **columns))


def values(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year))


@pytest.fixture(scope="module")
def keyed_sim():
    return Microsimulation(dataset=keyed_dataset())


def test_a_table_without_keyed_columns_loads_as_given():
    table = firm_table()
    assert firm_table_for_year(table, 2026) is table
    assert firm_table_for_year(None, 2026) is None


def test_the_keyed_value_applies_from_its_year(keyed_sim):
    for year in (2024, 2025):
        assert values(keyed_sim, "firm_rateable_value", year).tolist() == LIST_2023
    for year in range(2026, 2034):
        assert values(keyed_sim, "firm_rateable_value", year).tolist() == LIST_2026
    # The 31 March 2026 value has no keyed column and stays the 2023 list's.
    assert (
        values(keyed_sim, "firm_rateable_value_march_2026", 2027).tolist() == LIST_2023
    )


def explicit_multi_year_sim():
    """The same firms given as a firm table for each year: the 2023 list to
    2025-26 and the 2026 list from 2026-27."""
    years = []
    for year in range(YEAR, 2033):
        rateable_value = LIST_2023 if year < 2026 else LIST_2026
        years.append(dataset(firm_table(firm_rateable_value=rateable_value), year=year))
    return Microsimulation(dataset=UKMultiYearDataset(datasets=years))


def test_rates_match_a_multi_year_dataset_bit_for_bit(keyed_sim):
    explicit = explicit_multi_year_sim()
    without_key = Microsimulation(dataset=dataset(firm_table()))
    for year in (2026, 2027):
        for variable in RATES_VARIABLES:
            keyed = values(keyed_sim, variable, year)
            assert np.array_equal(keyed, values(explicit, variable, year)), (
                variable,
                year,
            )
        # The keyed value matters: the cap binds and the supplement is paid.
        assert values(keyed_sim, "firm_transitional_relief", year).sum() > 0
        assert values(keyed_sim, "firm_transitional_relief_supplement", year).sum() > 0
        assert not np.array_equal(
            values(keyed_sim, "firm_business_rates", year),
            values(without_key, "firm_business_rates", year),
        )


def test_the_latest_key_at_or_before_the_year_wins():
    list_2029 = [140_000.0, 95_000.0, 310_000.0]
    # Column order does not matter.
    table = firm_table(
        firm_rateable_value__2029=list_2029,
        firm_rateable_value__2026=LIST_2026,
    )
    simulation = Microsimulation(dataset=dataset(table))
    expected = {
        2025: LIST_2023,
        2026: LIST_2026,
        2028: LIST_2026,
        2029: list_2029,
        2030: list_2029,
    }
    for year, rateable_value in expected.items():
        assert values(simulation, "firm_rateable_value", year).tolist() == (
            rateable_value
        )


@pytest.mark.parametrize(
    "column, message",
    [
        ("firm_turnover__2026", "no base column 'firm_turnover'"),
        ("firm_id__2026", "keys firm_id"),
        ("employment_income__2026", "a person variable"),
        ("council_tax__2026", "a household variable"),
        ("not_a_variable__2026", "not a variable"),
    ],
)
def test_a_keyed_column_that_cannot_load_raises(column, message):
    data = dataset(firm_table(**{column: [1.0, 2.0, 3.0]}))
    with pytest.raises(ValueError, match=message):
        data.validate()
    with pytest.raises(ValueError, match=message):
        Microsimulation(dataset=data)


def test_other_columns_naming_no_variable_are_skipped():
    data = dataset(firm_table(source=["a", "b", "c"], note__2026_04=[0, 0, 0]))
    data.validate()
    simulation = Microsimulation(dataset=data)
    assert values(simulation, "firm_rateable_value", 2026).tolist() == LIST_2023


def test_a_missing_keyed_value_runs_the_formula():
    # firm_vat_taxable_turnover adds the firm's taxable supplies.
    table = firm_table(
        firm_standard_rated_supplies=[500_000.0, 700_000.0, 900_000.0],
        firm_vat_taxable_turnover=[1_000_000.0, 2_000_000.0, 3_000_000.0],
        firm_vat_taxable_turnover__2026=[1_100_000.0, np.nan, 3_300_000.0],
    )
    data = dataset(table)
    data.validate()
    simulation = Microsimulation(dataset=data)
    turnover = {
        year: values(simulation, "firm_vat_taxable_turnover", year).tolist()
        for year in (2025, 2026)
    }
    assert turnover[2025] == [1_000_000, 2_000_000, 3_000_000]
    assert turnover[2026] == [1_100_000, 700_000, 3_300_000]


def test_a_missing_keyed_value_without_a_formula_is_refused():
    data = keyed_dataset(firm_rateable_value__2027=[1.0, np.nan, 2.0])
    with pytest.raises(ValueError, match="firm_rateable_value__2027"):
        data.validate()


def same_results(first, second, years):
    for year in years:
        for variable in RATES_VARIABLES + ["firm_vat_taxable_turnover"]:
            assert np.array_equal(
                values(first, variable, year), values(second, variable, year)
            ), (variable, year)


def test_saving_copying_and_loading_keep_keyed_columns(tmp_path):
    data = keyed_dataset(
        firm_standard_rated_supplies=[500_000.0, 700_000.0, 900_000.0],
        firm_vat_taxable_turnover=[1_000_000.0, 2_000_000.0, 3_000_000.0],
        firm_vat_taxable_turnover__2026=[1_100_000.0, np.nan, 3_300_000.0],
    )
    stored = data.firm.copy()
    simulation = Microsimulation(dataset=data)
    # Loading leaves the stored table as given.
    pd.testing.assert_frame_equal(data.firm, stored)
    pd.testing.assert_frame_equal(data.copy().firm, stored)

    path = str(tmp_path / "keyed.h5")
    data.save(path)
    loaded = UKSingleYearDataset(file_path=path)
    pd.testing.assert_frame_equal(
        loaded.firm.reset_index(drop=True), stored, check_dtype=False
    )
    same_results(Microsimulation(dataset=loaded), simulation, (2024, 2025, 2026))

    # A multi-year dataset resolves each year's own table for that year.
    years = []
    for year in (2024, 2025, 2026):
        copied = data.copy()
        copied.time_period = str(year)
        years.append(copied)
    multi_year = UKMultiYearDataset(datasets=years)
    multi_path = str(tmp_path / "keyed_multi_year.h5")
    multi_year.save(multi_path)
    loaded_multi_year = UKMultiYearDataset(file_path=multi_path)
    for year in (2024, 2026):
        pd.testing.assert_frame_equal(
            loaded_multi_year[year].firm.reset_index(drop=True),
            stored,
            check_dtype=False,
        )
    multi_year_sim = Microsimulation(dataset=multi_year)
    same_results(
        Microsimulation(dataset=loaded_multi_year), multi_year_sim, (2024, 2025, 2026)
    )
    assert values(multi_year_sim, "firm_rateable_value", 2026).tolist() == LIST_2026


def test_an_export_gives_the_resolved_values(keyed_sim):
    for year, rateable_value in ((2024, LIST_2023), (2026, LIST_2026)):
        exported = UKSingleYearDataset.from_simulation(keyed_sim, fiscal_year=year)
        assert exported.firm["firm_rateable_value"].tolist() == rateable_value
        assert not any("__" in str(column) for column in exported.firm.columns)


def test_a_dataset_of_households_alone_is_unchanged():
    data = dataset()
    data.validate()
    alone = Microsimulation(dataset=data)
    with_firms = Microsimulation(dataset=keyed_dataset())
    assert alone.populations["firm"].count == 0
    for year in (2024, 2026):
        assert np.array_equal(
            values(alone, "household_net_income", year),
            values(with_firms, "household_net_income", year),
        )
