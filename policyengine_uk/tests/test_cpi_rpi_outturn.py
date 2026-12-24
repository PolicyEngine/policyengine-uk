"""Stored CPI and RPI outturn growth is ONS calendar-year growth (#3244).

``yoy_growth.yaml`` holds growth over calendar years. Each level below is the
mean of the twelve monthly index values from January to December, from the ONS
files released on 16 December 2026:

- CPI all items, D7BT, 2015 = 100:
  https://www.ons.gov.uk/economy/inflationandpriceindices/timeseries/d7bt/mm23
- RPI all items, CHAW, January 1987 = 100:
  https://www.ons.gov.uk/economy/inflationandpriceindices/timeseries/chaw/mm23
"""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

GROWTH = system.parameters.gov.economic_assumptions.yoy_growth.obr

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
    # Stored to four decimal places.
    assert stored == pytest.approx(ons_growth(series, year), abs=6e-5)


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
