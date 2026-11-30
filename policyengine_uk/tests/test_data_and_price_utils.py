from types import SimpleNamespace as Node

import numpy as np
from numpy.testing import assert_allclose, assert_array_equal
from policyengine_core.parameters import Parameter, ParameterNode
from policyengine_core.periods import period

from policyengine_uk import Simulation
from policyengine_uk.utils.bus_fares import has_bus_journeys, single_fare_cap_change
from policyengine_uk.utils.carbon import (
    CARBON_CATEGORIES,
    carbon_intensities,
    published_emissions,
)
from policyengine_uk.utils.company_car import (
    co2_emissions_figure,
    share_of_year_available,
)
from policyengine_uk.utils.create_ahc_deflator import get_parameter_values
from policyengine_uk.utils.energy_price_guarantee import ni_epg_calculation
from policyengine_uk.utils.household_subset import (
    HouseholdSubset,
    household_subset,
    whole_population_value,
)
from policyengine_uk.utils.input_dataframe_export import input_dataframe
from policyengine_uk.utils.supplied_inputs import set_model_value


def test_bus_journeys_count_a_supplied_zero_and_ignore_computed_defaults():
    year = period("2025")
    simulation = Simulation(situation={"people": {"a": {"age": {"2025": 40}}}})
    simulation.calculate("local_bus_trips", year)
    assert not has_bus_journeys(simulation.persons, year)
    simulation.set_input("other_local_bus_trips", year, [0])
    assert has_bus_journeys(simulation.persons, year)


def test_bus_fare_change_weights_ticket_classes_and_the_days_of_each_cap():
    def cap(values):
        return ParameterNode("fare", data={"cap": {"values": values}})

    # The year has 365 days, with 270 days before 1 January.
    reference = cap({"2024-04-06": 2})
    schedule = cap({"2024-04-06": 2, "2025-01-01": 3})
    # Only a £4 fare changes. A quarter of tickets cost that fare.
    assert_allclose(
        single_fare_cap_change([1.5, 4], [0.75, 0.25], schedule, reference, 2024),
        0.25 * 95 / 365,
    )
    assert_allclose(
        single_fare_cap_change([4], [1], reference, schedule, 2024), -95 / 365
    )
    assert single_fare_cap_change([], [], schedule, reference, 2024) == 0


def test_carbon_intensities_keep_category_order_and_use_fallbacks():
    categories = CARBON_CATEGORIES
    emissions = {
        name.removesuffix("_consumption"): 2 * (i + 1)
        for i, name in enumerate(categories)
    }
    spending = dict.fromkeys(categories, 10)
    spending[categories[1]] = 0
    spending[categories[2]] = -1
    carbon = Node(
        emissions=emissions, intensity={categories[1]: 0.01, categories[2]: 0.03}
    )
    parameters = Node(
        household=Node(consumption=Node(total_by_category=spending, carbon=carbon))
    )
    assert_allclose(
        carbon_intensities(lambda _: parameters, "2025"),
        [0.2, 0.01, 0.03, 0.8, 1, 1.2, 1.4, 1.6, 1.8, 2, 2.2, 2.4],
    )
    assert published_emissions(lambda _: parameters, "2025") == 156


def test_company_car_rounds_emissions_down_and_bounds_availability():
    simulation = Simulation(
        situation={
            "people": {
                str(i): {
                    "age": {"2025": 40},
                    "company_car_fuel_type": {"2025": fuel},
                    "company_car_co2_emissions": {"2025": emissions},
                    "company_car_availability": {"2025": share},
                }
                for i, (fuel, emissions, share) in enumerate(
                    [
                        ("PETROL", 129.99, 0.25),
                        ("ELECTRIC", 120, 1.2),
                        ("PETROL", -1, -0.5),
                        ("PETROL", 0.99, 0),
                    ]
                )
            },
        }
    )
    year = period("2025")
    simulation.tracer.record_calculation_start("co2_emissions_figure", year)
    try:
        assert_array_equal(
            co2_emissions_figure(simulation.persons, year), [129, 0, 0, 0]
        )
    finally:
        simulation.tracer.record_calculation_end()
    assert_allclose(
        share_of_year_available(simulation.persons, period("2025")), [0.25, 1, 0, 0]
    )


def test_deflator_reads_january_inclusive_and_keeps_zero():
    param = Parameter("index", data={"values": {"2024-01-01": 0, "2024-04-01": 101}})
    assert get_parameter_values(param, 2023, 2025) == {2024: 0, 2025: 101}
    assert get_parameter_values(param, 2025, 2024) == {}


def test_energy_relief_checks_country_bills_and_explicit_zero_use():
    month = period("2023-01")
    people = {str(i): {"age": {"2023": 40}} for i in range(6)}
    households = {
        name: {
            "members": [name],
            "country": {"2023": country},
            "electricity_consumption_kwh": {"2023-01": electricity},
            "gas_consumption_kwh": {"2023-01": gas},
            "ni_epg_full_rate_applies": {"2023-01": full},
            "monthly_domestic_energy_consumption": {"2023-01": bill},
        }
        for name, (country, electricity, gas, full, bill) in zip(
            people,
            [
                ("NORTHERN_IRELAND", 100, 200, True, 100),
                ("NORTHERN_IRELAND", 100, 200, True, 5),
                ("NORTHERN_IRELAND", 0, 0, False, 0),
                ("NORTHERN_IRELAND", -1, 200, True, 100),
                ("NORTHERN_IRELAND", 100, 200, False, 100),
                ("ENGLAND", 100, 200, True, 100),
            ],
        )
    }
    simulation = Simulation(situation={"people": people, "households": households})
    # 13.6083p per kWh of electricity and 3.8932p per kWh of gas, plus 5% VAT.
    simulation.tracer.record_calculation_start("ni_epg_calculation", month)
    try:
        relief, calculable = ni_epg_calculation(
            simulation.household, month, simulation.tax_benefit_system.parameters
        )
    finally:
        simulation.tracer.record_calculation_end()
    assert_allclose(relief, [22.464435, 0, 0, 0, 0, 0])
    assert_array_equal(calculable, [True, False, True, False, False, False])


def test_household_subset_projects_and_expands_in_original_order():
    amounts = np.array([10, -20, 30], dtype=np.int16)
    whole = HouseholdSubset(object(), None, 3)
    subset = HouseholdSubset(object(), np.array([0, 2]), 3)
    empty = HouseholdSubset(object(), np.array([], dtype=int), 3)
    assert whole.take(amounts) is whole.expand(amounts) is amounts
    assert_array_equal(subset.take(amounts), [10, 30])
    expanded = subset.expand(np.array([40, -5], dtype=np.int16))
    assert_array_equal(expanded, [40, 0, -5])
    assert expanded.dtype == amounts.dtype
    assert_array_equal(empty.expand(empty.take(amounts)), [0, 0, 0])


def test_whole_population_value_reads_ancestor_positions_only_in_a_subset():
    simulation = Simulation(
        situation={
            "people": {"a": {"age": {"2025": 30}}, "b": {"age": {"2025": 40}}},
            "households": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
            "benunits": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
        }
    )
    year = period("2025")
    assert whole_population_value(simulation.persons, "age", year) is None
    with household_subset(simulation, "test_subset", np.array([False, True])) as subset:
        subset.simulation.set_input("age", year, [50])
        assert_array_equal(
            whole_population_value(subset.simulation.persons, "age", year), [40]
        )


def test_input_export_projects_group_values_and_keeps_explicit_zero():
    simulation = Simulation(
        situation={
            "people": {
                "a": {"age": {"2025": 40}, "income_tax": {"2025": 0}},
                "b": {"age": {"2025": 41}},
            },
            "households": {"home": {"members": ["a", "b"], "rent": {"2025": 1000}}},
        }
    )
    simulation.calculate("local_bus_trips", "2025")
    set_model_value(simulation, "self_employment_income", "2025", [80, 0])
    result = input_dataframe(simulation)
    assert_array_equal(result["age__2025"], [40, 41])
    assert_array_equal(result["rent__2025"], [1000, 1000])
    assert result["income_tax__2025"].iloc[0] == 0
    assert "local_bus_trips__2025" not in result
    assert "self_employment_income__2025" not in result
