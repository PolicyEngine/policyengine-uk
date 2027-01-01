"""Growth indices include their first listed year's growth (#2692).

By default the generator sets the index to 1 in the first listed year and
multiplies growth only from the next year, so the first listed growth was
never in the index. Each series below sets ``index_base_year`` to the year
before, so its first step is that growth. Fixed levels in INDEX_BASES
change the starting level but preserve the first step. Only an
input dated before the first growth year reads that step.
Dataset projection reads ``yoy_growth`` directly, except for residential
property, which reads the five-decimal ``obr.house_prices`` index, so its
yearly ratios can move slightly.

A reform can state growth in or before the base year. The index then starts in
the reform's first year and grows by the reform's rate from the next.
"""

from functools import lru_cache

import pandas as pd
import pytest
from policyengine_core.model_api import YEAR
from policyengine_core.parameters import Parameter

from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import (
    PROJECTION_END_YEAR,
    apply_uprating,
    extend_single_year_dataset,
)
from policyengine_uk.entities import Household
from policyengine_uk.model_api import Reform, Scenario, Variable
from policyengine_uk.parameters.gov.economic_assumptions.create_economic_assumption_indices import (
    create_economic_assumption_indices,
)
from policyengine_uk.tax_benefit_system import GENERATION_STEPS, statutory_parameters
from policyengine_uk.utils.uk_totals import KEYS, components, total_name, uk_totals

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
    # Generated: min(RPI in the previous year, 5%) from 2015.
    "obr.private_pension_index": 2015,
    # Generated: the previous year's earnings growth from 2022.
    "obr.lagged_average_earnings": 2022,
    # Generated: the UK totals' growth, from the first year in which either of
    # the two indices they combine moves. CPI's index starts in 2009.
    "uk_totals.per_capita_gdp": 2021,
    "uk_totals.consumer_price_index": 2010,
    # Generated: GDP per head, with savings income from 2022 to 2025.
    "obr.per_capita.savings_income_then_gdp": 2021,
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
    # Work back from the fixed levels using the rounded ONS growth rates.
    # Private pensions include 2014 RPI (256.0333 / 250.1083 - 1 = 2.37%).
    expected_base = {
        "obr.private_pension_index": 1.07632
        / (1.0237 * 1.0098 * 1.0174 * 1.0358 * 1.0334 * 1.0256 * 1.015 * 1.0405),
        # CPI from 2010 to 2021 and population growth in 2021.
        "uk_totals.consumer_price_index": 1.30316
        / (
            1.033
            * 1.0446
            * 1.028
            * 1.0257
            * 1.0147
            * 1.0005
            * 1.0064
            * 1.0269
            * 1.0248
            * 1.0178
            * 1.0088
            * 1.0258
            * 1.0036
        ),
    }
    if series in expected_base:
        assert index(series, first - 1) == pytest.approx(
            expected_base[series], rel=1e-12
        )
    else:
        assert index(series, first - 1) == 1
    assert growth(series, first) != 0
    assert index(series, first) / index(series, first - 1) == pytest.approx(
        1 + growth(series, first), rel=ROUNDING
    )


@pytest.mark.parametrize("series", FIRST_GROWTH_YEAR)
def test_index_is_flat_before_its_base_year(series):
    # Backdating carries the base level back, so no growth is invented
    # before the first listed year.
    first = FIRST_GROWTH_YEAR[series]
    if first <= 2015:
        assert index(series, first - 2) is None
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
    # The indices read a rate on 1 January, so they take this one from 2025.
    # Dataset projection takes it from the fiscal year it starts in, 2024.
    "population from April 2024": {"ons.population": {"2024-04-06.2030-04-05": 0.03}},
    # The last listed rate is for 2073. A rate that ends during that year gives
    # way to the listed one on 1 January 2074.
    "population until June 2073": {"ons.population": {"2024-01-01.2073-06-30": 0.03}},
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
        for year in range(2015, 2080):

            def step(series):
                levels = tree.get_child(INDICES + series)
                return levels(f"{year + 1}-01-01") / levels(f"{year}-01-01")

            # The three levels may each be rounded to five decimals.
            assert step(total) == pytest.approx(
                step(column) * step("ons.population"), rel=3 * ROUNDING
            ), (total, year)


@pytest.mark.parametrize(
    "reform, wealth, weight, health",
    [
        # D7BT annual means: 108.7500 / 107.8000 - 1 rounds to 0.0088.
        ("current law", 100, 1_000, 100.88),
        ("population from its base year", 100, 1_000, 100.88),
        ("GDP and population from their base year", 100, 1_000, 100.88),
    ],
)
def test_uk_totals_dated_2019_stay_in_step_in_2020(reform, wealth, weight, health):
    simulation = simulation_with_uk_totals(UK_TOTAL_REFORMS[reform], 2019)

    def value(name):
        return float(simulation.calculate(name, 2020)[0])

    assert value("corporate_wealth") == pytest.approx(wealth, rel=1e-4)
    assert value("household_weight") == pytest.approx(weight, rel=1e-4)
    assert value("health_consumption") == pytest.approx(health, abs=0.01)
    assert value("uk_total_corporate_wealth") == pytest.approx(
        wealth * weight, rel=1e-4
    )
    assert value("uk_total_health_consumption") == pytest.approx(
        health * weight, abs=0.01
    )


def test_a_uk_total_takes_the_listed_rate_after_a_reform_ends_in_the_last_year():
    # Population falls by 0.1% in 2074 and CPI grows by 2%: 0.999 x 1.02 is
    # 1.01898, not the 1.03 x 1.02 = 1.0506 of the reform's years.
    simulation = simulation_with_uk_totals(
        UK_TOTAL_REFORMS["population until June 2073"], 2025
    )
    level = simulation.tax_benefit_system.parameters.get_child(
        INDICES + "uk_totals.consumer_price_index"
    )
    assert level("2074-01-01") / level("2073-01-01") == pytest.approx(
        1.01898, rel=ROUNDING
    )


COLUMNS = [component for key in KEYS for component in components(key)]
SHARES = ["shareholding", "consumption_shareholding"]
WEIGHTS = {
    "weights of 600 and 400": [600.0, 400.0],
    "weights of one": [1.0, 1.0],
    # Each household then counts as one, in every year.
    "no weights": None,
}


def whole_uk_dataset(weights, year):
    # Two households with £100 of each column, which are the whole UK.
    ids = [1, 2]
    household = pd.DataFrame(
        {
            "household_id": ids,
            "region": ["LONDON"] * 2,
            "tenure_type": ["OWNED_OUTRIGHT"] * 2,
            "council_tax": [0.0] * 2,
            "rent": [0.0] * 2,
            **{column: [100.0] * 2 for column in COLUMNS},
        }
    )
    if weights is not None:
        household["household_weight"] = weights
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": [40] * 2,
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=household.assign(**uk_totals(household)),
        fiscal_year=year,
    )


@lru_cache(maxsize=None)
def tree_under(reform):
    return simulation_with_uk_totals(
        UK_TOTAL_REFORMS[reform], 2025
    ).tax_benefit_system.parameters


@pytest.fixture(scope="module", autouse=True)
def release_trees():
    # Drop the cached parameter trees once this module's tests are done,
    # instead of keeping them for the rest of the test process.
    yield
    tree_under.cache_clear()


def projected_households(reform, year, weights=WEIGHTS["weights of 600 and 400"]):
    projected = extend_single_year_dataset(
        whole_uk_dataset(weights, year), tree_under(reform)
    )
    return {
        later: projected[later].household
        for later in range(year, PROJECTION_END_YEAR + 1)
    }


@pytest.mark.parametrize("weights", WEIGHTS)
@pytest.mark.parametrize("reform", UK_TOTAL_REFORMS)
@pytest.mark.parametrize("year", [2015, 2019, 2023])
def test_a_projected_datasets_uk_totals_stay_the_sums_of_its_columns(
    reform, year, weights
):
    households = projected_households(reform, year, WEIGHTS[weights])
    for later, household in households.items():
        assert ("household_weight" in household) == (weights != "no weights")
        # uk_totals weighs each household one where there are no weights.
        for total, expected in uk_totals(household).items():
            assert household[total].to_numpy() == pytest.approx(expected, rel=1e-6), (
                total,
                later,
            )


@pytest.mark.parametrize(
    "reform, weights, total",
    [
        # £100 grows to £100.88. Weights that add up to 1,000 grow by 0.36%.
        ("current law", 1_003.6, 101_243.168),
        # The reform makes that 3%: 1,030 x £100.88.
        ("population from its base year", 1_030, 103_906.40),
    ],
)
def test_a_2019_datasets_spending_total_grows_with_its_weights(reform, weights, total):
    household = projected_households(reform, 2019)[2020]
    assert household["household_weight"].sum() == pytest.approx(weights, rel=1e-6)
    assert household[total_name("health_consumption")].iloc[0] == pytest.approx(
        total, abs=0.01
    )


@pytest.mark.parametrize("reform", ["current law", "population from its base year"])
def test_a_2019_dataset_without_weights_leaves_population_out_of_its_total(reform):
    # Two households with £100 each, which grows to £100.88: £201.76 in all.
    household = projected_households(reform, 2019, None)[2020]
    assert household[total_name("health_consumption")].iloc[0] == pytest.approx(
        201.76, rel=1e-6
    )


def assert_uk_totals_match(simulation, years, rel):
    for year in years:

        def value(name):
            return simulation.calculate(name, year).astype(float)

        weight = value("household_weight")
        for column in COLUMNS:
            assert value(total_name(column)) == pytest.approx(
                [(value(column) * weight).sum()] * 2, rel=rel
            ), (column, year)
        for share in SHARES:
            assert (value(share) * weight).sum() == pytest.approx(1, rel=rel), (
                share,
                year,
            )


@pytest.mark.parametrize("weights", WEIGHTS)
@pytest.mark.parametrize("reform", ["current law", "population until June 2073"])
@pytest.mark.parametrize("year", [2019, 2024])
def test_a_simulations_weighted_shares_of_uk_totals_add_up_to_one(
    reform, year, weights
):
    simulation = Simulation(
        dataset=whole_uk_dataset(WEIGHTS[weights], year),
        scenario=Scenario(
            parameter_changes={
                YOY + name: change for name, change in UK_TOTAL_REFORMS[reform].items()
            }
        ),
    )
    # After PROJECTION_END_YEAR the indices carry the columns, the weights and
    # the totals, with later levels rounded to five decimals.
    assert_uk_totals_match(
        simulation, range(year, PROJECTION_END_YEAR + 5), rel=3 * ROUNDING
    )


@pytest.mark.parametrize("weights", WEIGHTS)
def test_a_multi_year_datasets_uk_totals_match_in_and_after_its_years(weights):
    # Loaded as it is, without projection, it holds two years. The indices
    # carry the last one forward.
    dataset = UKMultiYearDataset(
        datasets=[whole_uk_dataset(WEIGHTS[weights], year) for year in (2024, 2025)]
    )
    assert_uk_totals_match(
        Simulation(dataset=dataset), range(2024, 2029), rel=3 * ROUNDING
    )


def test_uk_totals_grow_with_weights_that_only_the_first_year_stores():
    # A simulation carries the 2023 weights through the years without them.
    years = [whole_uk_dataset([600.0, 400.0], year) for year in (2023, 2024, 2025)]
    for later in years[1:]:
        later.household = later.household.drop(columns="household_weight")
    projected = apply_uprating(
        UKMultiYearDataset(datasets=years), tree_under("current law")
    )
    assert_uk_totals_match(
        Simulation(dataset=projected), range(2023, 2028), rel=3 * ROUNDING
    )


def test_a_uk_total_follows_weights_set_after_it_is_read():
    simulation = Simulation(dataset=whole_uk_dataset(None, 2024))
    name = total_name("health_consumption")
    last, later = PROJECTION_END_YEAR, PROJECTION_END_YEAR + 2

    def growth_of(variable):
        return float(
            simulation.calculate(variable, later)[0]
            / simulation.calculate(variable, last)[0]
        )

    column = growth_of("health_consumption")
    assert growth_of(name) == pytest.approx(column, rel=1e-6)
    simulation.set_input("household_weight", last, [1.0, 1.0])
    population = index("ons.population", later) / index("ons.population", last)
    assert population > 1.001
    assert growth_of("household_weight") == pytest.approx(population, rel=1e-6)
    assert growth_of(name) == pytest.approx(column * population, rel=3 * ROUNDING)


def test_a_situations_uk_total_grows_with_the_uks_population():
    # The household is one of many, so the total is not the sum of what the
    # situation holds. It grows by CPI and population, weight or no weight.
    def total_in_2027(**weight):
        simulation = Simulation(
            situation={
                "people": {"adult": {"age": {2026: 40}}},
                "benunits": {"benunit": {"members": ["adult"]}},
                "households": {
                    "household": {
                        "members": ["adult"],
                        "uk_total_health_consumption": {2026: 1_000_000},
                        **weight,
                    }
                },
            }
        )
        return float(simulation.calculate("uk_total_health_consumption", 2027)[0])

    expected = (
        1_000_000
        * (1 + growth("obr.consumer_price_index", 2027))
        * (1 + growth("ons.population", 2027))
    )
    assert total_in_2027() == pytest.approx(expected, rel=2 * ROUNDING)
    assert total_in_2027(household_weight={2026: 1_000}) == total_in_2027()


def test_a_reforms_own_variable_named_like_a_uk_total_keeps_its_index():
    class uk_total_visits(Variable):
        value_type = float
        entity = Household
        definition_period = YEAR
        label = "visits by all UK households"
        uprating = INDICES + "obr.consumer_price_index"

    class add_visits(Reform):
        def apply(self):
            self.add_variable(uk_total_visits)

    simulation = Simulation(dataset=whole_uk_dataset(None, 2024), reform=add_visits)
    simulation.set_input("uk_total_visits", 2033, [100.0, 100.0])
    prices = index("obr.consumer_price_index", 2034) / index(
        "obr.consumer_price_index", 2033
    )
    assert simulation.calculate("uk_total_visits", 2034) == pytest.approx(
        [100 * prices] * 2, rel=1e-6
    )


@pytest.mark.parametrize(
    "year, reform, expected",
    [
        # Population is flat before 2021. CPI grows by 0.88%.
        (2019, "current law", 100_880.00),
        # January levels precede the April reform. £102.50 × 1,000
        # × 1.03770 / 1.02773, using the five-decimal population index.
        (2023, "population from April 2024", 103_494.35),
    ],
)
def test_first_year_weight_uses_population_index(year, reform, expected):
    years = []
    for date in range(year, year + 3):
        data = whole_uk_dataset([1_000.0, 0.0], date)
        household = data.household.iloc[:1].copy()
        if date != year:
            household = household.drop(columns="household_weight")
        years.append(
            UKSingleYearDataset(
                person=data.person.iloc[:1].copy(),
                benunit=data.benunit.iloc[:1].copy(),
                household=household,
                fiscal_year=date,
            )
        )
    projected = apply_uprating(UKMultiYearDataset(datasets=years), tree_under(reform))
    simulation = Simulation(
        dataset=projected,
        scenario=Scenario(
            parameter_changes={
                YOY + name: change for name, change in UK_TOTAL_REFORMS[reform].items()
            }
        ),
    )
    total = projected[year + 1].household["uk_total_health_consumption"].iloc[0]
    assert total == pytest.approx(expected, abs=0.01)
    for later in (year + 1, year + 2):
        weight = float(simulation.calculate("household_weight", later)[0])
        for column in COLUMNS:
            amount = float(simulation.calculate(column, later)[0])
            total = float(simulation.calculate(total_name(column), later)[0])
            assert total == pytest.approx(amount * weight, abs=0.01), column
        for share in SHARES:
            value = float(simulation.calculate(share, later)[0])
            assert value * weight == pytest.approx(1, rel=1e-6), share
