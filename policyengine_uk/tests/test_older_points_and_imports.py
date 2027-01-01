"""Vehicle Excise and Registration Act 1994, Schedule 1, paras 1ZA and 1GC–1GE."""

import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.tests.test_vehicle_tax_entered_none import CAR, PARTNER, duty

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


@pytest.mark.parametrize("fuel", ["PETROL", "ELECTRIC", "ALTERNATIVE_FUEL"])
@pytest.mark.parametrize(
    "year,price,expected",
    [
        # Schedule 2 para 25(4) exempted a certified zero in 2024.
        (2024, 30000, 0.0000),
        (2024, 45000, 0.0000),
        # In 2026 the £200 ordinary rate rises to £640 only above £50,000.
        (2026, 45000, 200.0000),
        (2026, 49999.99, 200.0000),
        (2026, 50000, 200.0000),
        (2026, 50000.01, 640.0000),
    ],
)
def test_zero_emission_import(year, price, expected, fuel):
    driver = dict(
        pip_m_category="STANDARD",
        car_is_used_import=True,
        car_fuel_type=fuel,
        car_co2_emissions=0,
        car_list_price=price,
    )
    assert duty(driver, year=year) == expected


@pytest.mark.parametrize(
    "age,expected",
    [
        (45, 2845.0000),
        (67, 2845.0000),
        (68, 5690.0000),
        (69, 5690.0000),
        (75, 5690.0000),
    ],
)
@pytest.mark.parametrize("category", ["pip_m_category", "adp_mobility_category"])
def test_none_before_points(age, expected, category):
    # At the 2024 assessment these drivers are two years younger. Pension
    # age is 66 for the boundary cases. No new award from that age (s83).
    # Below it, Schedule 1 para 1ZA halves £5,690 to £2,845.
    driver = {"age": age, category: {2023: "NONE"}, "pip_m_points": {2024: 8}}
    country = "SCOTLAND" if category == "adp_mobility_category" else "ENGLAND"
    assert duty(driver, PARTNER | {"age": 72}, country=country) == expected


@pytest.mark.parametrize(
    "history",
    [
        dict(pip_m_points={2022: 8, 2024: 8}, pip_m_category={2023: "NONE"}),
        dict(pip_m_points={2024: 8}, pip_m_category={2022: "ENHANCED", 2023: "NONE"}),
    ],
)
def test_linked_mobility(history):
    # SI 2013/377 reg 27(4) links the previous award ending one year ago.
    assert duty(dict(age=75, **history), PARTNER) == 2845.0000


@pytest.mark.parametrize(
    "country,removed,expected",
    [
        ("ENGLAND", "pip", 5690.0000),
        ("ENGLAND", "pip_m", 5690.0000),
        ("SCOTLAND", "adult_disability_payment", 5690.0000),
        ("SCOTLAND", "adp_mobility", 5690.0000),
        ("ENGLAND", "adp_mobility", 2845.0000),
        ("SCOTLAND", "pip_m", 2845.0000),
    ],
)
def test_mobility_reform(country, removed, expected):
    class Remove(Reform):
        def apply(self):
            self.neutralize_variable(removed)

    # Paragraph 1ZA needs a payable mobility component under the applicable
    # scheme. Removing the other scheme leaves £5,690 / 2.
    driver = CAR | dict(car_first_registration_date="2026-05-01")
    sim = Simulation(
        reform=Remove,
        situation={
            "people": {
                "driver": {
                    **{name: {2026: value} for name, value in driver.items()},
                    "pip_m_points": {2024: 8},
                },
                "partner": {"age": {2026: 38}, "pip_m_category": {2025: "ENHANCED"}},
            },
            "benunits": {"couple": {"members": ["driver", "partner"]}},
            "households": {
                "home": {"members": ["driver", "partner"], "country": {2026: country}}
            },
        },
    )
    assert sim.calculate("car_vehicle_excise_duty", 2026)[0] == expected
