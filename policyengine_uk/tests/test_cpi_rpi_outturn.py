"""Stored CPI and RPI outturn growth is ONS calendar-year growth (#3244).

``yoy_growth.yaml`` holds growth over calendar years. Each level below is the
mean of the twelve monthly index values from January to December, from the ONS
files released on 16 December 2026:

- CPI all items, D7BT, 2015 = 100:
  https://www.ons.gov.uk/economy/inflationandpriceindices/timeseries/d7bt/mm23
- RPI all items, CHAW, January 1987 = 100:
  https://www.ons.gov.uk/economy/inflationandpriceindices/timeseries/chaw/mm23
"""

import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.model_api import Scenario
from policyengine_uk.system import system

GROWTH = system.parameters.gov.economic_assumptions.yoy_growth.obr
INDICES = system.parameters.gov.economic_assumptions.indices.obr

FIRST_LEVEL_YEAR = 2008
ONS_LEVELS = {
    "consumer_price_index": [
        *(84.7250, 86.5750, 89.4333, 93.4250, 96.0417, 98.5083),  # 2008 to 2013
        *(99.9583, 100.0083, 100.6500, 103.3583, 105.9167, 107.8000),  # to 2019
        *(108.7500, 111.5583, 121.6583, 130.5417, 133.8583, 138.3667),  # to 2025
    ],
    "rpi": [
        *(214.8250, 213.6833, 223.5583, 235.1833, 242.7250, 250.1083),
        *(256.0333, 258.5417, 263.0500, 272.4750, 281.5833, 288.8000),
        *(293.1417, 305.0000, 340.3333, 373.3167, 386.7000, 402.6750),
    ],
}


def ons_growth(series, year):
    position = year - FIRST_LEVEL_YEAR
    levels = ONS_LEVELS[series]
    return levels[position] / levels[position - 1] - 1


@pytest.mark.parametrize("year", range(2009, 2022))
@pytest.mark.parametrize("series", ONS_LEVELS)
def test_growth_to_2021_is_ons_calendar_year_growth(series, year):
    stored = getattr(GROWTH, series)(f"{year}-01-01")
    assert stored == round(ons_growth(series, year), 4)


@pytest.mark.parametrize("year", range(2022, 2026))
@pytest.mark.parametrize("series", ONS_LEVELS)
def test_obr_outturn_from_2022_has_the_same_basis(series, year):
    # The OBR's own figures differ from the ONS averages by up to 0.04 points.
    # Growth between financial-year averages differs by 0.07 points or more.
    stored = getattr(GROWTH, series)(f"{year}-01-01")
    assert stored == pytest.approx(ons_growth(series, year), abs=5e-4)


def situation(year, **person):
    return {
        "people": {"adult": {"age": {year: 70}, **person}},
        "benunits": {"benunit": {"members": ["adult"]}},
        "households": {"household": {"members": ["adult"]}},
    }


@pytest.mark.parametrize(
    "earlier_year, earlier_level, later_level",
    [
        pytest.param(2015, 100.0083, 100.6500, id="2015-to-2016"),
        pytest.param(2019, 107.8000, 108.7500, id="2019-to-2020"),
        pytest.param(2020, 108.7500, 111.5583, id="2020-to-2021"),
    ],
)
def test_real_income_prices_rise_by_the_ons_amount(
    earlier_year, earlier_level, later_level
):
    sim = Simulation(situation=situation(2026))
    earlier = sim.calculate("inflation_adjustment", earlier_year)[0]
    later = sim.calculate("inflation_adjustment", earlier_year + 1)[0]
    assert earlier / later == pytest.approx(later_level / earlier_level, abs=1e-4)


def test_private_pension_entered_for_2021_rises_by_rpi_in_2022():
    # Private pensions rise by the previous calendar year's RPI, up to 5%:
    # 305.0000 / 293.1417 = 1.04045 in 2022, so £10,000 becomes £10,404.53.
    sim = Simulation(situation=situation(2021, private_pension_income={2021: 10_000}))
    pension = sim.calculate("private_pension_income", 2022)[0]
    # The stored growth is rounded to four decimal places.
    assert pension == pytest.approx(10_404.53, abs=0.6)


# £10,000 in 2015, raised each year by the year before's RPI growth, up to 5%:
# 0.98%, 1.74%, 3.58%, 3.34%, 2.56%, 1.50%, 4.05%, then 5% twice (RPI rose by
# 11.58% in 2022 and 9.69% in 2023) and 3.59%.
PENSION_ENTERED_FOR_2015 = {
    2016: 10_098.00,
    2017: 10_273.71,
    2018: 10_641.50,
    2019: 10_996.93,
    2020: 11_278.45,
    2021: 11_447.63,
    2022: 11_911.26,
    2023: 12_506.82,
    2024: 13_132.16,
    2025: 13_603.61,
}


def pension_dataset(year, pensions):
    """Made-up people, each living alone."""
    ids = list(range(1, len(pensions) + 1))
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": 70,
                "private_pension_income": pensions,
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": 1.0,
                "region": "LONDON",
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        ),
        fiscal_year=year,
    )


def test_private_pension_entered_for_2015_rises_by_rpi_every_year():
    sim = Simulation(situation=situation(2015, private_pension_income={2015: 10_000}))
    for year, expected in PENSION_ENTERED_FOR_2015.items():
        pension = sim.calculate("private_pension_income", year)[0]
        assert pension == pytest.approx(expected, abs=0.1), year


def test_private_pension_in_2015_data_rises_by_rpi_every_year():
    dataset = pension_dataset(2015, [10_000.0, 0.0, 20_000.0])
    projected = extend_single_year_dataset(dataset, system.parameters, end_year=2025)
    for year, expected in PENSION_ENTERED_FOR_2015.items():
        pensions = projected[year].person["private_pension_income"].tolist()
        assert pensions == pytest.approx([expected, 0, 2 * expected], abs=0.1), year


def test_a_reform_to_past_rpi_moves_a_pension_the_same_in_both_ways():
    # RPI growth of 10% in 2016 raises 2017's pension by the 5% limit, where
    # current law's 1.74% gives £10,174.
    rpi = "gov.economic_assumptions.yoy_growth.obr.rpi"
    scenario = Scenario(parameter_changes={rpi: {"2016": 0.10}})
    entered = situation(2016, private_pension_income={2016: 10_000})
    sim = Simulation(situation=entered, scenario=scenario)
    projected = extend_single_year_dataset(
        pension_dataset(2016, [10_000.0]),
        sim.tax_benefit_system.parameters,
        end_year=2017,
    )
    from_data = projected[2017].person["private_pension_income"].tolist()
    from_entry = sim.calculate("private_pension_income", 2017).tolist()
    assert from_data == pytest.approx([10_500], abs=0.01)
    assert from_entry == pytest.approx([10_500], abs=0.01)


def test_worked_household_real_income_rises_from_2020_to_2025():
    # In 2026 prices, with the CPI index at 1.66019 in 2026, 1.61012 in 2025
    # and 1.29848 / 1.0258 = 1.26582 in 2020: 20,000 x 1.66019 / 1.26582 =
    # £26,231 and 25,700 x 1.66019 / 1.61012 = £26,499.
    real_incomes = []
    for year, net_income in ((2020, 20_000), (2025, 25_700)):
        entered = situation(year)
        entered["households"]["household"]["household_net_income"] = {year: net_income}
        sim = Simulation(situation=entered)
        real_incomes.append(sim.calculate("real_household_net_income", year)[0])
    assert real_incomes == pytest.approx([26_231.02, 26_499.19], abs=0.05)


# The levels these indices had before CPI and RPI growth to 2021 was corrected:
# in the last year whose growth the correction changes, and in 2025.
LEVELS_BEFORE = {
    "consumer_price_index": {2021: 1.29848, 2025: 1.61012},
    "rpi": {2021: 1.30407, 2025: 1.72166},
    "lagged_cpi": {2022: 1.29848, 2025: 1.55763},
    "private_pension_index": {2022: 1.07632, 2025: 1.22925},
}


@pytest.mark.parametrize("series", LEVELS_BEFORE)
def test_later_index_levels_are_the_ones_before_the_correction(series):
    index = getattr(INDICES, series)
    for year, level in LEVELS_BEFORE[series].items():
        assert index(f"{year}-01-01") == level


@pytest.mark.parametrize("series", LEVELS_BEFORE)
def test_earlier_index_levels_follow_the_stored_growth(series):
    index, growth = getattr(INDICES, series), getattr(GROWTH, series)
    for year in range(2016, min(LEVELS_BEFORE[series]) + 1):
        step = index(f"{year}-01-01") / index(f"{year - 1}-01-01")
        assert step == pytest.approx(1 + growth(f"{year}-01-01"), rel=1e-12)


def test_a_reform_to_past_growth_leaves_later_index_levels():
    cpi = "gov.economic_assumptions.yoy_growth.obr.consumer_price_index"
    scenario = Scenario(parameter_changes={cpi: {"2018": 0.05}})
    sim = Simulation(situation=situation(2026), scenario=scenario)
    reformed = sim.tax_benefit_system.parameters.gov.economic_assumptions.indices.obr
    for series in LEVELS_BEFORE:
        for year in (2022, 2026, 2031, 2074):
            date = f"{year}-01-01"
            assert getattr(reformed, series)(date) == getattr(INDICES, series)(date)
    # 2018 keeps its level, so prices in 2017 are lower: 1.23284 / 1.05.
    assert reformed.consumer_price_index("2017-01-01") == pytest.approx(
        INDICES.consumer_price_index("2018-01-01") / 1.05, rel=1e-12
    )


def test_a_reform_to_past_growth_leaves_a_later_housing_benefit_limit():
    # In 2029 the band of £365 a week starts at £20,664.61 a year, and the band
    # below ends there. An income of £20,664.64 entered for 2029 is above it,
    # whatever CPI growth was in 2018. When the reform moved every later index
    # level, rounding put the line at £20,664.72, and this person below it.
    cpi = "gov.economic_assumptions.yoy_growth.obr.consumer_price_index"
    entered = {
        "housing_benefit_individual_non_dep_deduction_eligible": True,
        "housing_benefit_non_dep_gross_income": 20_664.64,
        "weekly_hours": 20,
    }
    people = {name: {2029: value} for name, value in entered.items()}
    benunit = {
        name: {2029: 0}
        for name in (
            "universal_credit_pre_benefit_cap",
            "child_tax_credit",
            "working_tax_credit",
            "child_benefit",
        )
    }
    household = situation(2029, **people)
    household["people"]["adult"]["age"] = {2029: 30}
    household["benunits"]["benunit"].update(benunit)
    # £105.20 a week in 2026, raised by the September CPI rises for 2027 to 2029.
    expected = 105.2 * 1.035 * 1.034 * 1.02 * 52
    for changes in ({}, {cpi: {"2018": 0.05}}):
        sim = Simulation(
            situation=household, scenario=Scenario(parameter_changes=changes)
        )
        deduction = sim.calculate(
            "household_benefits_individual_non_dep_deduction", 2029
        )[0]
        assert deduction == pytest.approx(expected, abs=0.01)


def test_uk_spending_keeps_its_later_levels():
    # Main combines the 2020 level with CPI and population growth in 2021.
    index = system.parameters.gov.economic_assumptions.indices.uk_totals.consumer_price_index
    assert index("2021") == round(1.24854 * 1.04 * 1.0036, 5)
    assert index("2025") == 1.67633
