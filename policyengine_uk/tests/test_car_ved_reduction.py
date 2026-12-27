"""Vehicle Excise and Registration Act 1994, Schedule 1 paragraphs 1 and 1ZA."""

import pytest

from policyengine_uk import Simulation


def duty(year, people, country="NORTHERN_IRELAND"):
    names = list(people)
    simulation = Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in inputs.items()}
                for name, inputs in people.items()
            },
            "benunits": {name: {"members": [name]} for name in names},
            "households": {"home": {"members": names, "country": {year: country}}},
        }
    )
    return simulation.calculate("car_vehicle_excise_duty", year).tolist()


MOTORIST = dict(
    age=44,
    pip_m_category="STANDARD",
    car_first_registration_date="2022-05-01",
    car_fuel_type="PETROL",
    car_list_price=22000,
    car_engine_size=1550,
    car_is_ved_exempt=False,
    car_has_no_emissions_certificate=True,
)


@pytest.mark.parametrize(
    "year, changes, main, full",
    [
        (2026, {}, 200, 375),
        (2026, dict(car_engine_size=1549), 200, 230),
        (
            2026,
            dict(car_has_no_emissions_certificate=False, car_co2_emissions=140),
            200,
            200,
        ),
        (
            2023,
            dict(
                car_first_registration_date="2023-05-01",
                car_has_no_emissions_certificate=False,
                car_co2_emissions=256,
            ),
            0,
            2605,
        ),
        (2026, dict(car_first_registration_date="1960-05-01"), 375, 0),
        (2026, dict(car_is_ved_exempt=True), 0, 0),
        (
            2024,
            dict(car_has_no_emissions_certificate=False, car_co2_emissions=0),
            190,
            0,
        ),
        (
            2024,
            dict(
                car_has_no_emissions_certificate=False,
                car_co2_emissions=90,
                car_list_price=60000,
                car_fuel_type="ALTERNATIVE_FUEL",
                car_is_qualifying_taxi=True,
            ),
            590,
            180,
        ),
        (
            2026,
            dict(
                car_first_registration_date="2026-05-01",
                car_has_no_emissions_certificate=False,
                car_fuel_type="DIESEL_NON_RDE2",
            ),
            10,
            135,
        ),
    ],
)
def test_standard_mobility(year, changes, main, full):
    car = MOTORIST | changes
    assert duty(year, {"driver": car}) == [main]
    for answer, amount in [("YES", full / 2), ("NO", full)]:
        assert duty(
            year, {"driver": dict(car, car_ved_reduction=answer)}
        ) == pytest.approx([amount], abs=0.01)


def test_second_car_in_another_family():
    other = dict(MOTORIST, pip_m_category="NONE")
    people = {"driver": dict(MOTORIST, car_ved_reduction="YES"), "other": other}
    assert duty(2026, people) == pytest.approx([187.50, 200], abs=0.01)
    other["car_ved_reduction"] = "NO"
    assert duty(2026, people) == pytest.approx([187.50, 375], abs=0.01)


def test_scottish_standard_mobility():
    car = dict(MOTORIST, pip_m_category="NONE", adp_mobility_category="STANDARD")
    assert duty(2026, {"driver": car}, "SCOTLAND") == [200]
    car["car_ved_reduction"] = "YES"
    assert duty(2026, {"driver": car}, "SCOTLAND") == pytest.approx([187.50], abs=0.01)


@pytest.mark.parametrize("category", ["NONE", "ENHANCED"])
def test_no_standard_mobility(category):
    car = dict(MOTORIST, pip_m_category=category)
    assert duty(2026, {"driver": car}) == pytest.approx([375], abs=0.01)


@pytest.mark.parametrize(
    "award, country",
    [
        ("pip_m", "NORTHERN_IRELAND"),
        ("pip", "NORTHERN_IRELAND"),
        ("adp_mobility", "SCOTLAND"),
        ("adult_disability_payment", "SCOTLAND"),
    ],
)
def test_mobility_award_entered_as_an_amount(award, country):
    """52 weeks at £30.30, the standard mobility rate in 2026-27."""
    car = dict(MOTORIST, pip_m_category="NONE", **{award: 52 * 30.30})
    assert duty(2026, {"driver": car}, country) == [200]
    for answer, amount in [("YES", 187.50), ("NO", 375)]:
        assert duty(
            2026, {"driver": dict(car, car_ved_reduction=answer)}, country
        ) == pytest.approx([amount], abs=0.01)


@pytest.mark.parametrize("award", ["pip_dl", "adp_daily_living"])
def test_daily_living_award_entered_as_an_amount(award):
    car = dict(MOTORIST, pip_m_category="NONE", **{award: 4_000})
    assert duty(2026, {"driver": car}) == pytest.approx([375], abs=0.01)


def test_mobility_and_answers_are_local_to_each_household():
    cars = {
        "eligible": dict(MOTORIST, car_ved_reduction="YES"),
        "unanswered": MOTORIST,
        "ordinary": dict(MOTORIST, pip_m_category="NONE"),
    }
    groups = {name: {"members": [name]} for name in cars}
    simulation = Simulation(
        situation={
            "people": {
                name: {key: {2026: value} for key, value in car.items()}
                for name, car in cars.items()
            },
            "benunits": groups,
            "households": groups,
        }
    )
    assert simulation.calculate(
        "car_vehicle_excise_duty", 2026
    ).tolist() == pytest.approx([187.50, 200, 375], abs=0.01)
