"""The fixed 2025 NTS benchmark is a regional annual rate, not observed travel.

Expected values come from the pinned DfT NTS0318 workbook (10 September 2026),
NTS0318a_trips column N, rather than this model's output. London N255 is
44.9944542735428; Underground M255 is 63.811447482763299 and the surface-rail
stages sheet NTS0318b_stages N255 is 48.577053773660197.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import STOCK, YEAR

MEAN = "nts_surface_rail_trips_reference_mean"
AVAILABLE = "nts_surface_rail_reference_available"
VINTAGE = "nts_surface_rail_reference_year"
VARIABLES = (MEAN, AVAILABLE, VINTAGE)
LONDON = 44.9944542735428
NORTH_WEST = 10.599598653380401
NORTH_EAST = 6.9479525413048799
YEARS = (2024, 2025, 2027, 2030)


def single_household(**geography):
    return Simulation(
        situation={
            "people": {"person": {"age": {2024: 40}}},
            "benunits": {"family": {"members": ["person"]}},
            "households": {"home": {"members": ["person"], **geography}},
        }
    )


def assert_reference(simulation, expected, period=2025):
    for variable, value in zip(VARIABLES, expected):
        np.testing.assert_allclose(
            np.asarray(simulation.calculate(variable, period)),
            [value],
            atol=0.00001,
            rtol=0,
        )


def test_household_geography_projects_to_interleaved_people_not_household_order():
    simulation = Simulation(
        situation={
            "people": {
                "london_child": {"age": {2025: 4}},
                "north_west_adult": {"age": {2025: 35}},
                "welsh_adult": {"age": {2025: 45}},
                "london_adult": {"age": {2025: 70}},
            },
            "benunits": {
                "london_family": {"members": ["london_adult", "london_child"]},
                "north_west_family": {"members": ["north_west_adult"]},
                "welsh_family": {"members": ["welsh_adult"]},
            },
            "households": {
                "north_west": {
                    "members": ["north_west_adult"],
                    "country": {2025: "ENGLAND"},
                    "region": {2025: "NORTH_WEST"},
                },
                "wales_with_default_london_region": {
                    "members": ["welsh_adult"],
                    "country": {2025: "WALES"},
                },
                "london": {
                    "members": ["london_adult", "london_child"],
                    "country": {2025: "ENGLAND"},
                    "region": {2025: "LONDON"},
                },
            },
        }
    )
    np.testing.assert_allclose(
        simulation.calculate(MEAN, 2025),
        [LONDON, NORTH_WEST, 0, LONDON],
        atol=0.00001,
        rtol=0,
    )
    np.testing.assert_array_equal(
        simulation.calculate(AVAILABLE, 2025), [True, True, False, True]
    )
    np.testing.assert_array_equal(
        simulation.calculate(VINTAGE, 2025), [2025, 2025, 0, 2025]
    )


def test_changed_country_and_region_inputs_invalidate_all_three_outputs():
    simulation = single_household(country={2025: "ENGLAND"}, region={2025: "LONDON"})
    assert_reference(simulation, (LONDON, True, 2025))
    simulation.set_input("country", 2025, ["SCOTLAND"])
    assert_reference(simulation, (0, False, 0))
    simulation.set_input("country", 2025, ["ENGLAND"])
    assert_reference(simulation, (LONDON, True, 2025))
    simulation.set_input("region", 2025, ["UNKNOWN"])
    assert_reference(simulation, (0, False, 0))
    simulation.set_input("region", 2025, ["NORTH_EAST"])
    assert_reference(simulation, (NORTH_EAST, True, 2025))
    simulation.set_input("country", 2025, ["UNKNOWN"])
    assert_reference(simulation, (0, False, 0))


@pytest.mark.parametrize("order", [(2030, 2024, 2025, 2027), (2024, 2027, 2030, 2025)])
def test_calculation_order_keeps_geography_and_fixed_vintage_separate(order):
    simulation = single_household(
        country={year: "ENGLAND" for year in YEARS},
        region={2024: "LONDON", 2025: "LONDON", 2027: "NORTH_WEST", 2030: "NORTH_EAST"},
    )
    expected = {
        2024: (0, False, 0),
        2025: (LONDON, True, 2025),
        2027: (NORTH_WEST, True, 2025),
        2030: (NORTH_EAST, True, 2025),
    }
    for year in order:
        assert_reference(simulation, expected[year], year)
    # A later cached result must never backfill the unavailable historical year.
    assert_reference(simulation, expected[2024], 2024)


@pytest.mark.parametrize("variable", VARIABLES)
def test_monthly_retrieval_preserves_the_annual_reference_and_historical_boundary(
    variable,
):
    simulation = single_household(
        country={2024: "ENGLAND", 2025: "ENGLAND"},
        region={2024: "LONDON", 2025: "LONDON"},
    )
    annual = simulation.calculate(variable, 2025)
    np.testing.assert_array_equal(simulation.calculate(variable, "2025-06"), annual)
    np.testing.assert_array_equal(simulation.calculate(variable, "2024-06"), [0])


def test_source_value_is_unrounded_surface_rail_trips_not_underground_or_stages():
    simulation = single_household(country={2025: "ENGLAND"}, region={2025: "LONDON"})
    result = float(simulation.calculate(MEAN, 2025)[0])
    assert result == pytest.approx(LONDON, abs=0.00001)
    assert result != pytest.approx(45, abs=0.00001)
    assert result != pytest.approx(63.811447482763299, abs=0.00001)
    assert result != pytest.approx(48.577053773660197, abs=0.00001)


def test_reference_lookup_does_not_create_observed_journeys_or_monetary_rail_usage():
    simulation = single_household(country={2025: "ENGLAND"}, region={2025: "LONDON"})
    existing = ("local_bus_trips", "rail_usage", "rail_subsidy_spending")
    before = {name: simulation.calculate(name, 2025).copy() for name in existing}
    assert_reference(simulation, (LONDON, True, 2025))
    for name in existing:
        np.testing.assert_array_equal(simulation.calculate(name, 2025), before[name])
        np.testing.assert_array_equal(before[name], [0])


@pytest.mark.parametrize("name", VARIABLES)
def test_reference_variables_are_registered_as_person_annual_stocks(name):
    simulation = single_household(country={2025: "ENGLAND"}, region={2025: "LONDON"})
    variable = simulation.tax_benefit_system.variables[name]
    assert variable.entity.key == "person"
    assert variable.definition_period == YEAR
    assert variable.quantity_type == STOCK
    assert variable.uprating is None
