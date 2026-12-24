"""Stored average earnings outturn is the OBR's calendar-year growth (#3248).

``yoy_growth.yaml`` holds growth over calendar years. The levels below are the
calendar-year rows of the average weekly earnings index (wages and salaries
divided by employees) in Table 1.6 of the economy tables published with the
OBR's October 2026 Economic and fiscal outlook, with 2008 = 100:
https://obr.uk/efo/economic-and-fiscal-outlook-october-2026/
"""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

GROWTH = system.parameters.gov.economic_assumptions.yoy_growth.obr.average_earnings

FIRST_LEVEL_YEAR = 2008
OBR_LEVELS = [
    *(100, 100.1278, 101.1363, 103.0806, 103.7431, 107.0933),  # 2008 to 2013
    *(109.3608, 110.7878, 113.5835, 116.8386, 119.8655, 123.4214),  # to 2019
    *(122.9996, 129.1707, 137.0951, 145.6200, 152.9174, 159.2232),  # to 2025
]


def level(year):
    return OBR_LEVELS[year - FIRST_LEVEL_YEAR]


@pytest.mark.parametrize("year", range(2009, 2022))
def test_growth_to_2021_is_obr_calendar_year_growth(year):
    # Stored to four decimal places.
    assert GROWTH(f"{year}-01-01") == pytest.approx(
        level(year) / level(year - 1) - 1, abs=6e-5
    )


@pytest.mark.parametrize("year", range(2022, 2026))
def test_growth_from_2022_has_the_same_basis(year):
    # 2022 to 2024 come from earlier forecasts, and the OBR has since revised
    # them by up to 0.09 points.
    assert GROWTH(f"{year}-01-01") == pytest.approx(
        level(year) / level(year - 1) - 1, abs=1e-3
    )


@pytest.mark.parametrize("year", [2018, 2019, 2020])
def test_pay_entered_for_a_past_year_grows_by_the_obr_amount(year):
    sim = Simulation(
        situation={
            "people": {
                "adult": {"age": {year: 40}, "employment_income": {year: 30_000}}
            },
            "benunits": {"benunit": {"members": ["adult"]}},
            "households": {"household": {"members": ["adult"]}},
        }
    )
    pay = sim.calculate("employment_income", year + 1)[0]
    # The stored growth is rounded to four decimal places.
    assert pay == pytest.approx(30_000 * level(year + 1) / level(year), abs=2)
