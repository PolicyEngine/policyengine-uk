"""Vehicle excise duty on cars from 1 April 2027 (#3284).

Budget 2026's Overview of Tax Legislation and Rates, Annex A, gives the rates
for 2027-28. The model held the 2026-27 rates.
"""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario


def duties(year, *cars, region="LONDON", scenario=None):
    """One adult for each car, in one household. Returns each car's duty."""
    names = [f"adult_{i}" for i in range(len(cars))]
    situation = {
        "people": {
            name: {
                "age": {year: 40},
                **{f"car_{key}": {year: value} for key, value in car.items()},
            }
            for name, car in zip(names, cars)
        },
        "benunits": {name: {"members": [name]} for name in names},
        "households": {"home": {"members": names, "region": {year: region}}},
    }
    sim = Simulation(situation=situation, scenario=scenario)
    amounts = sim.calculate("car_vehicle_excise_duty", year).tolist()
    assert sim.calculate("vehicle_excise_duty", year)[0] == pytest.approx(sum(amounts))
    return amounts


def new_car(co2, fuel="PETROL"):
    return dict(first_registration_date="2027-05-01", co2_emissions=co2, fuel_type=fuel)


# Highest CO2 in each band, or one over the band below for the last.
FIRST_YEAR = [
    (1, 120),
    (50, 120),
    (51, 140),
    (75, 140),
    (90, 295),
    (100, 380),
    (110, 425),
    (130, 475),
    (150, 585),
    (170, 1475),
    (190, 2375),
    (225, 3575),
    (255, 5070),
    (256, 5950),
]


def test_first_licence_by_co2():
    cars = [new_car(co2) for co2, _ in FIRST_YEAR]
    assert duties(2027, *cars) == [rate for _, rate in FIRST_YEAR]


def test_first_licence_for_diesels_that_miss_rde2_is_one_band_up():
    expected = {
        # Table 2's first row runs from 0 g/km, so there is no £10 band.
        0: 140,
        50: 140,
        75: 295,
        90: 380,
        100: 425,
        110: 475,
        130: 585,
        150: 1475,
        170: 2375,
        190: 3575,
        225: 5070,
        255: 5950,
        256: 5950,
    }
    cars = [new_car(co2, "DIESEL_NON_RDE2") for co2 in expected]
    assert duties(2027, *cars) == list(expected.values())


def test_a_new_electric_car_pays_10():
    assert duties(2027, new_car(0, "ELECTRIC")) == [10]


def test_cars_registered_from_march_2001_to_march_2017():
    expected = {
        100: 20,
        110: 20,
        120: 35,
        130: 180,
        140: 210,
        150: 235,
        165: 290,
        175: 340,
        185: 375,
        200: 430,
        225: 465,
        255: 795,
        256: 825,
    }
    cars = [
        dict(first_registration_date="2010-06-01", co2_emissions=co2)
        for co2 in expected
    ]
    assert duties(2027, *cars) == list(expected.values())
    # Registered before 23 March 2006: band K at most.
    old = dict(first_registration_date="2005-06-01", co2_emissions=256)
    assert duties(2027, old) == [465]


def test_later_licences_and_the_expensive_car_supplement():
    later = dict(first_registration_date="2025-06-01", co2_emissions=120)
    cars = [
        later,
        # £40,000 exactly pays no supplement; a pound more pays 210 + 460.
        {**later, "list_price": 40_000},
        {**later, "list_price": 40_001},
        # An electric car: the limit is £50,000.
        {**later, "co2_emissions": 0, "fuel_type": "ELECTRIC", "list_price": 50_000},
        {**later, "co2_emissions": 0, "fuel_type": "ELECTRIC", "list_price": 50_001},
        # In its seventh licence year the supplement has ended.
        dict(
            first_registration_date="2021-06-01", co2_emissions=120, list_price=60_000
        ),
    ]
    assert duties(2027, *cars) == [210, 210, 670, 210, 670, 210]


def test_cars_registered_before_march_2001_by_engine_size():
    cars = [
        dict(first_registration_date="1999-06-01", engine_size=size)
        for size in (0, 1549, 1550)
    ]
    assert duties(2027, *cars) == [240, 240, 390]


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
def test_a_couple_with_two_cars_in_every_nation(region):
    """£210 for the 2020 car and £180 for the 2010 one: £390 (£370 in 2026-27)."""
    cars = [
        dict(first_registration_date="2020-05-01", co2_emissions=120),
        dict(first_registration_date="2010-06-01", co2_emissions=125),
    ]
    assert duties(2027, *cars, region=region) == [210, 180]
    assert duties(2026, *cars, region=region) == [200, 170]


def test_negative_emissions_count_as_zero():
    assert duties(2027, new_car(-5), new_car(0)) == [10, 10]


def test_no_car_and_an_exempt_car_pay_nothing():
    exempt = dict(first_registration_date="2020-05-01", is_ved_exempt=True)
    assert duties(2027, {}, exempt) == [0, 0]


def test_a_reform_to_the_standard_rate():
    reform = Scenario(
        parameter_changes={"gov.dft.vehicle_excise_duty.standard_rate": {2027: 300}}
    )
    car = dict(first_registration_date="2020-05-01", co2_emissions=120)
    assert duties(2027, car, scenario=reform) == [300]
