from types import SimpleNamespace as Node

import numpy as np
import pandas as pd
import pytest
from policyengine_core.periods import period

from policyengine_uk.utils.carbon import CARBON_CATEGORIES
from policyengine_uk.utils.uk_totals import (
    carried_uk_emissions,
    carried_uk_total,
    uk_totals,
)
from policyengine_uk.utils.water.forecast_water_bills import (
    WATER_BILLS,
    charging_year_inflation,
    historical_growth,
    project_water_bills,
)

YEAR = period(2025)
FOOD, ALCOHOL = CARBON_CATEGORIES[:2]


def test_uk_totals_weight_supplied_components_and_fill_missing_components():
    table = pd.DataFrame(
        {
            "household_weight": [2, 0, 3],
            "corporate_wealth": [100, 1_000, -20],
            FOOD: [10, 1_000, 5],
        }
    )
    totals = uk_totals(table)
    assert totals["uk_total_corporate_wealth"] == 140.0
    assert totals["uk_total_private_pension_wealth"] == 0.0
    assert totals[f"uk_total_{FOOD}"] == 35.0
    assert totals[f"uk_total_{ALCOHOL}"] == 0.0


def test_uk_totals_default_to_unit_weights_and_accept_an_empty_table():
    assert uk_totals(pd.DataFrame({FOOD: [12, -2]}))[f"uk_total_{FOOD}"] == 10.0
    empty = uk_totals(pd.DataFrame())
    assert empty
    assert set(empty.values()) == {0.0}


def test_carried_uk_total_adds_each_households_components_and_preserves_zero():
    columns = {
        "uk_total_corporate_wealth": [15, -5, 0],
        "uk_total_private_pension_wealth": [20, 8, 0],
    }

    def household(name, when):
        assert when == YEAR
        return np.array(columns[name])

    np.testing.assert_array_equal(
        carried_uk_total(household, "corporate_sector_wealth", YEAR), [35, 3, 0]
    )
    with pytest.raises(ValueError, match="is not a key with UK totals"):
        carried_uk_total(household, "unknown", YEAR)


@pytest.mark.parametrize(
    "food, alcohol, expected", [([20, 10, 0], [6, 2, 0], [4, 1.5, 0]), ([], [], [])]
)
def test_carried_emissions_use_each_categorys_intensity_and_zero_spending_fallback(
    food, alcohol, expected
):
    def household(name, when):
        assert when == YEAR
        return np.array(
            {f"uk_total_{FOOD}": food, f"uk_total_{ALCOHOL}": alcohol}.get(
                name, [0] * len(food)
            )
        )

    spending = dict.fromkeys(CARBON_CATEGORIES, 0)
    spending[FOOD] = 100
    emissions = {
        category.removesuffix("_consumption"): 0 for category in CARBON_CATEGORIES
    }
    emissions[FOOD.removesuffix("_consumption")] = 5
    fallback = dict.fromkeys(CARBON_CATEGORIES, 0)
    fallback[ALCOHOL] = 0.5
    consumption = Node(
        total_by_category=spending, carbon=Node(emissions=emissions, intensity=fallback)
    )

    def parameters(_):
        return Node(household=Node(consumption=consumption))

    np.testing.assert_allclose(
        carried_uk_emissions(household, YEAR, parameters), expected
    )


def test_historical_water_growth_uses_nominal_index_rounded_to_one_decimal():
    # Multiplying the bills by CPIH gives index levels of 100, 101.1, 109.2 and 116.0.
    expected = {2022: 0.011, 2023: 0.080, 2024: 0.062}
    assert historical_growth() == expected
    assert {year: WATER_BILLS(f"{year}-01-01") for year in expected} == expected


@pytest.mark.parametrize("year, expected", [(2025, 0.0327), (2029, 0.0214)])
def test_water_inflation_reads_the_previous_calendar_year(year, expected):
    assert charging_year_inflation(year) == pytest.approx(expected)


def test_water_projection_combines_history_outturn_and_rounded_forecasts():
    frame = project_water_bills()
    assert frame.columns.tolist() == ["year", "growth", "source"]
    assert frame["year"].tolist() == list(range(2022, 2030))
    assert frame["growth"].tolist() == [
        0.011,
        0.080,
        0.062,
        0.27,
        0.054,
        0.062,
        0.062,
        0.050,
    ]
    assert frame["source"].tolist() == (
        ["Ofwat real bills and CPIH"] * 3
        + ["published (stored)"] * 2
        + ["PR24 final determinations and OBR CPIH"] * 3
    )
