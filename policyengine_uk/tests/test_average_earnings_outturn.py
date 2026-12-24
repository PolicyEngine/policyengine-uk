"""Stored average earnings outturn is the OBR's calendar-year growth (#3248).

``yoy_growth.yaml`` holds growth over calendar years. The levels below are the
calendar-year rows of the average weekly earnings index (wages and salaries
divided by employees) in Table 1.6 of the economy tables published with the
OBR's October 2026 Economic and fiscal outlook, with 2008 = 100:
https://obr.uk/efo/economic-and-fiscal-outlook-october-2026/
"""

import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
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


def test_housing_service_charges_in_a_2021_dataset_grow_by_2021_earnings():
    # Dataset projection grows service charges by the year before's earnings
    # growth: £1,000 x 1.0502 in 2022, then x 1.0614 in 2023.
    data = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [40],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": ["LONDON"],
                "tenure_type": ["RENT_PRIVATELY"],
                "rent": [12_000.0],
                "council_tax": [1_500.0],
                "housing_service_charges": [1_000.0],
            }
        ),
        fiscal_year=2021,
    )
    projected = extend_single_year_dataset(data, system.parameters, end_year=2023)
    for year, charge in ((2021, 1_000), (2022, 1_050.20), (2023, 1_114.68)):
        assert projected[year].household["housing_service_charges"].item() == (
            pytest.approx(charge, abs=0.01)
        ), year
