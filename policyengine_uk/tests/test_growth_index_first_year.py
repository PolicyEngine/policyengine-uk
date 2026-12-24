"""Growth indices include their first listed year's growth (#2692).

The index generator puts an index of 1 in a series' first listed year and
multiplies growth only from the next year, so the first listed growth was
never in the index. Each series below sets ``index_base_year`` to the year
before, so the index is 1 there and its first step is that growth. Only an
input dated before the first growth year reads that step.
Dataset projection reads ``yoy_growth`` directly, except for residential
property, which reads the five-decimal ``obr.house_prices`` index, so its
yearly ratios can move slightly.

A reform can state growth in or before the base year. The index is then 1 in
the reform's first year and grows by the reform's rate from the next.
"""

import pytest
from policyengine_core.parameters import Parameter

from policyengine_uk import Simulation, parameters
from policyengine_uk.model_api import Scenario
from policyengine_uk.parameters.gov.economic_assumptions.create_economic_assumption_indices import (
    create_economic_assumption_indices,
)
from policyengine_uk.tax_benefit_system import GENERATION_STEPS, statutory_parameters

YOY = "gov.economic_assumptions.yoy_growth."
INDICES = "gov.economic_assumptions.indices."

# Series and their first listed growth year.
FIRST_GROWTH_YEAR = {
    "obr.per_capita.gdp": 2021,
    "obr.per_capita.mixed_income": 2021,
    "obr.house_prices": 2021,
    "obr.mortgage_interest": 2021,
    "obr.petrol_spending_litre_proxy": 2021,
    "obr.diesel_spending_litre_proxy": 2021,
    "orr.per_capita.rail_passenger_journeys": 2021,
    "ons.population": 2021,
    # Generated: min(RPI in the previous year, 5%) from 2020.
    "obr.private_pension_index": 2020,
    # Generated: the previous year's earnings growth from 2022.
    "obr.lagged_average_earnings": 2022,
    # Generated: the UK totals' growth, from the first year in which either of
    # the two indices they combine moves. CPI's index is 1 in 2009.
    "uk_totals.per_capita_gdp": 2021,
    "uk_totals.consumer_price_index": 2010,
}

# Index levels are rounded to 5 decimal places as they cumulate, so a ratio
# of two levels matches the growth only to about 1e-5.
ROUNDING = 2e-5


def growth(series, year):
    return parameters.get_child(YOY + series)(f"{year}-01-01")


def index(series, year):
    return parameters.get_child(INDICES + series)(f"{year}-01-01")


def test_each_base_year_is_the_year_before_the_first_growth():
    # Read before processing backdates each series to 2015, on every series
    # that sets a base year, generated ones included.
    tree = statutory_parameters()
    for step in GENERATION_STEPS:
        tree = step(tree)
        if step is create_economic_assumption_indices:
            break
    first_growth_year = {}
    for series in tree.get_child(YOY.rstrip(".")).get_descendants():
        if not isinstance(series, Parameter):
            continue
        base_year = (series.metadata or {}).get("index_base_year")
        if base_year is None:
            continue
        first = min(int(value.instant_str[:4]) for value in series.values_list)
        assert base_year == first - 1, series.name
        first_growth_year[series.name.removeprefix(YOY)] = first
    assert first_growth_year == FIRST_GROWTH_YEAR


@pytest.mark.parametrize("series", FIRST_GROWTH_YEAR)
def test_index_includes_the_first_growth_year(series):
    # For example rail: 2021 / 2020 = 2.5433, not 1.
    first = FIRST_GROWTH_YEAR[series]
    assert index(series, first - 1) == 1
    assert growth(series, first) != 0
    assert index(series, first) / index(series, first - 1) == pytest.approx(
        1 + growth(series, first), rel=ROUNDING
    )


@pytest.mark.parametrize("series", FIRST_GROWTH_YEAR)
def test_index_is_flat_before_its_base_year(series):
    # Backdating carries the base year's 1 back, so no growth is invented
    # before the first listed year.
    first = FIRST_GROWTH_YEAR[series]
    for year in range(2015, first):
        assert index(series, year) == 1


@pytest.mark.parametrize("series", FIRST_GROWTH_YEAR)
def test_later_steps_still_follow_their_growth(series):
    first = FIRST_GROWTH_YEAR[series]
    for year in range(first + 1, 2040):
        assert index(series, year) / index(series, year - 1) == pytest.approx(
            1 + growth(series, year), rel=ROUNDING
        ), year


def test_capital_gains_index_still_copies_gdp_per_person():
    # capital_gains_projection.py copies the per-person GDP index exactly.
    for year in range(2015, 2040):
        assert index("capital_gains", year) == index("obr.per_capita.gdp", year)


def gdp_per_person_index_under(change):
    simulation = Simulation(
        situation={
            "people": {"adult": {"age": {2025: 40}}},
            "benunits": {"benunit": {"members": ["adult"]}},
            "households": {"household": {"members": ["adult"]}},
        },
        scenario=Scenario(parameter_changes={YOY + "obr.per_capita.gdp": change}),
    )
    reformed = simulation.tax_benefit_system.parameters.get_child(
        INDICES + "obr.per_capita.gdp"
    )
    return lambda year: reformed(f"{year}-01-01")


def test_an_undated_growth_reform_starts_the_index_in_its_first_year():
    # An undated change runs from 2000, before the 2020 base year.
    level = gdp_per_person_index_under(0.03)
    assert level(2000) == 1
    # 1.03, 1.03 x 1.03 and 1.0609 x 1.03 = 1.092727, to five decimals.
    assert [level(year) for year in (2001, 2002, 2003)] == [1.03, 1.0609, 1.09273]
    # The listed rates, such as 8.92% in 2021, no longer apply.
    for year in (2020, 2021, 2022, 2031):
        assert level(year) / level(year - 1) == pytest.approx(1.03, rel=ROUNDING), year


def test_a_growth_reform_from_the_base_year_grows_the_index_by_its_rate():
    level = gdp_per_person_index_under({"2020-01-01.2022-12-31": 0.03})
    for year in range(2015, 2021):
        assert level(year) == 1, year
    # 3% in 2021 and 2022, then the listed 5.22% in 2023:
    # 1.0609 x 1.0522 = 1.11627898, to five decimals.
    assert [level(year) for year in (2021, 2022, 2023)] == [1.03, 1.0609, 1.11628]


def test_direct_rail_input_dated_2020_grows_by_the_2021_step():
    # A 2020 input queried for 2021 is carried forward by the index ratio.
    # Before #2692 the 2020 and 2021 levels were both 1, so it stayed at
    # 100 rather than 100 x 2.5433.
    simulation = Simulation(
        situation={
            "people": {"adult": {"age": {2020: 40, 2021: 41}}},
            "benunits": {"benunit": {"members": ["adult"]}},
            "households": {
                "household": {
                    "members": ["adult"],
                    "rail_usage": {2020: 100.0},
                }
            },
        }
    )
    assert float(simulation.calculate("rail_usage", 2021)[0]) == pytest.approx(
        254.33, abs=0.01
    )


# Each UK total and the growth series of the household column it sums.
UK_TOTALS = {
    "uk_totals.per_capita_gdp": "obr.per_capita.gdp",
    "uk_totals.consumer_price_index": "obr.consumer_price_index",
}
BASE_YEARS_ONLY = "2020-01-01.2023-12-31"
UK_TOTAL_REFORMS = {
    "current law": {},
    "population from its base year": {"ons.population": {BASE_YEARS_ONLY: 0.03}},
    "GDP and population from their base year": {
        "obr.per_capita.gdp": {BASE_YEARS_ONLY: 0.03},
        "ons.population": {BASE_YEARS_ONLY: 0.02},
    },
    "GDP, undated": {"obr.per_capita.gdp": 0.03},
    "population, undated": {"ons.population": 0.01},
    "CPI from 2018": {"obr.consumer_price_index": {"2018-01-01.2030-12-31": 0.05}},
}


def simulation_with_uk_totals(changes, year):
    # £100 of wealth and of spending for each of 1,000 households, which are
    # the whole UK.
    return Simulation(
        situation={
            "people": {"adult": {"age": {year: 40}}},
            "benunits": {"benunit": {"members": ["adult"]}},
            "households": {
                "household": {
                    "members": ["adult"],
                    "household_weight": {year: 1_000},
                    "corporate_wealth": {year: 100},
                    "uk_total_corporate_wealth": {year: 100_000},
                    "health_consumption": {year: 100},
                    "uk_total_health_consumption": {year: 100_000},
                }
            },
        },
        scenario=Scenario(
            parameter_changes={YOY + name: change for name, change in changes.items()}
        ),
    )


@pytest.mark.parametrize("reform", UK_TOTAL_REFORMS)
def test_uk_totals_grow_as_the_columns_and_weights_they_sum(reform):
    simulation = simulation_with_uk_totals(UK_TOTAL_REFORMS[reform], 2025)
    tree = simulation.tax_benefit_system.parameters
    for total, column in UK_TOTALS.items():
        for year in range(2015, 2040):

            def step(series):
                levels = tree.get_child(INDICES + series)
                return levels(f"{year + 1}-01-01") / levels(f"{year}-01-01")

            # Each of the three levels is rounded to five decimals.
            assert step(total) == pytest.approx(
                step(column) * step("ons.population"), rel=3 * ROUNDING
            ), (total, year)


@pytest.mark.parametrize(
    "reform, wealth, weight, health",
    [
        # CPI grew 0.6% in 2020. The other two indices start that year.
        ("current law", 100, 1_000, 100.6),
        ("population from its base year", 100, 1_000, 100.6),
        ("GDP and population from their base year", 100, 1_000, 100.6),
    ],
)
def test_uk_totals_dated_2019_stay_in_step_in_2020(reform, wealth, weight, health):
    simulation = simulation_with_uk_totals(UK_TOTAL_REFORMS[reform], 2019)

    def value(name):
        return float(simulation.calculate(name, 2020)[0])

    assert value("corporate_wealth") == pytest.approx(wealth, rel=1e-4)
    assert value("household_weight") == pytest.approx(weight, rel=1e-4)
    assert value("health_consumption") == pytest.approx(health, rel=1e-4)
    assert value("uk_total_corporate_wealth") == pytest.approx(
        wealth * weight, rel=1e-4
    )
    assert value("uk_total_health_consumption") == pytest.approx(
        health * weight, rel=1e-4
    )
