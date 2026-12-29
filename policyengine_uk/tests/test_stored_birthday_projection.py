"""Stored birthday phases survive the dataset projection horizon.

The observations are synthetic. Five months before 6 October is 6 May;
whole age82 in2033 therefore gives6 May1951. The pension comparison uses
an explicit same-year birthday input as a control, with default UK modifiers.
No fixed birth date across model years or new pension-split schema is assumed.
"""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.periods import period as period_
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.model_api import Variable
from policyengine_uk.scenarios import no_economic_assumptions
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.supplied_inputs import is_model_value, set_model_value


pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

MONTHS = "months_since_last_birthday"
BASE_YEAR = 2031
FUTURE_YEAR = 2033
CPI = "gov.economic_assumptions.indices.obr.consumer_price_index"


def observed_year(year=BASE_YEAR, months=5.0, age=82.0):
    """Two equally weighted men in separate households and benefit units."""
    ids = np.array([1, 2])
    people = {
        "person_id": ids,
        "person_benunit_id": ids,
        "person_household_id": ids,
        "age": age,
        "gender": "MALE",
        "state_pension_reported": 13_000.0,
    }
    if months is not None:
        people[MONTHS] = np.broadcast_to(np.asarray(months, dtype=float), 2).copy()
    return UKSingleYearDataset(
        person=pd.DataFrame(people),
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


def data_simulation(months=5.0, years=None, **options):
    # A multi-year container leaves exactly these observations materialized.
    if years is None:
        years = [observed_year(months=months)]
    return Simulation(dataset=UKMultiYearDataset(datasets=years), **options)


def outcomes(simulation, year):
    result = {}
    for name in (
        "person_id",
        MONTHS,
        "date_of_birth",
        "state_pension_age_date",
        "state_pension_type",
        "state_pension",
    ):
        values = simulation.calculate(name, year)
        # Top-level UK calculations already decode enum values to strings.
        result[name] = np.asarray(values).copy()
    return result


@pytest.mark.parametrize("year", [2033, 2040])
def test_stored_phase_preserves_same_year_dates_and_pensions_after_subsampling(year):
    # Keep the native single-year projection and every default UK modifier.
    simulation = Simulation(dataset=observed_year())
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2032), [5.0, 5.0])
    whole = outcomes(simulation, year)
    explicit = simulation.clone()
    explicit.set_input(MONTHS, year, [5.0, 5.0])
    control = outcomes(explicit, year)
    sampled = simulation.clone()
    sampled.subsample(n=1, seed=0, time_period=2032)
    sample = outcomes(sampled, year)

    expected_birth = (year - 82) * 10_000 + 506
    np.testing.assert_array_equal(control[MONTHS], [5.0, 5.0])
    np.testing.assert_array_equal(control["date_of_birth"], [expected_birth] * 2)
    assert control["state_pension_type"].tolist() == ["NEW", "NEW"]
    assert np.all(control["state_pension"] > 0)
    assert sample["person_id"].tolist() == [1]
    np.testing.assert_array_equal(whole[MONTHS], [5.0, 5.0])
    np.testing.assert_array_equal(sample[MONTHS], [5.0])
    for name in (
        "date_of_birth",
        "state_pension_age_date",
        "state_pension_type",
        "state_pension",
    ):
        np.testing.assert_array_equal(whole[name], control[name])
        np.testing.assert_array_equal(sample[name], whole[name][[0]])


@pytest.mark.parametrize("months, month_day", [(0.0, 1006), (5.0, 506)])
def test_zero_is_an_actual_stored_phase(months, month_day):
    simulation = data_simulation(months=months)
    np.testing.assert_array_equal(
        simulation.calculate(MONTHS, FUTURE_YEAR), [months] * 2
    )
    np.testing.assert_array_equal(
        simulation.calculate("date_of_birth", FUTURE_YEAR),
        [1951 * 10_000 + month_day] * 2,
    )


def test_latest_earlier_and_current_observations_take_precedence():
    simulation = data_simulation(
        years=[observed_year(2030, months=2.0), observed_year(2032, months=5.0)]
    )
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2031), [2.0, 2.0])
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), [5.0, 5.0])
    simulation.set_input(MONTHS, 2033, [7.0, 8.0])
    simulation.set_input(MONTHS, 2036, [1.0, 2.0])
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), [7.0, 8.0])
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2034), [7.0, 8.0])
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2036), [1.0, 2.0])


def test_a_future_only_input_does_not_replace_the_earlier_draw():
    simulation = data_simulation(months=None)
    simulation.set_input(MONTHS, 2035, [1.0, 2.0])
    # Two equal weights occupy quarter/three-quarter points of the year.
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), [9.0, 3.0])
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2035), [1.0, 2.0])
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2036), [1.0, 2.0])


def test_multi_year_inputs_keep_native_values_and_latest_period_precedence():
    simulation = data_simulation(months=None)
    simulation.set_input(MONTHS, "year:2029:5", [4.0, 8.0])
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2034), [4.0, 8.0])
    simulation.set_input(MONTHS, 2032, [1.0, 2.0])
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2034), [1.0, 2.0])
    simulation.set_input(MONTHS, "year:2032:2", [7.0, 9.0])
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2034), [7.0, 9.0])


@pytest.mark.parametrize("copy_kind", ["clone", "named-branch"])
def test_copies_inherit_inputs_and_keep_local_replacements_separate(copy_kind):
    original = data_simulation()
    copied = (
        original.clone() if copy_kind == "clone" else original.get_branch("birthday")
    )
    np.testing.assert_array_equal(copied.calculate(MONTHS, 2033), [5.0, 5.0])
    copied.set_input(MONTHS, 2032, [1.0, 2.0])
    np.testing.assert_array_equal(copied.calculate(MONTHS, 2033), [1.0, 2.0])
    np.testing.assert_array_equal(original.calculate(MONTHS, 2033), [5.0, 5.0])


def test_a_subset_local_input_precedes_the_whole_population_fallback():
    original = data_simulation()
    with household_subset(
        original, "birthday-subset", np.array([True, False])
    ) as subset:
        assert subset.person.tolist() == [0]
        branch = subset.simulation
        branch.set_input(MONTHS, 2032, [1.0])
        np.testing.assert_array_equal(branch.calculate(MONTHS, 2033), [1.0])
    np.testing.assert_array_equal(original.calculate(MONTHS, 2033), [5.0, 5.0])


def test_replacement_and_deletion_refresh_the_later_answer():
    simulation = data_simulation()
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), [5.0, 5.0])
    simulation.set_input(MONTHS, BASE_YEAR, [1.0, 2.0])
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), [1.0, 2.0])
    simulation.delete_arrays(MONTHS, period_(BASE_YEAR))
    # Deletion removes that period; discard later computed values explicitly.
    simulation.drop_computed_arrays()
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), [9.0, 3.0])
    simulation.set_input(MONTHS, BASE_YEAR, [4.0, 8.0])
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), [4.0, 8.0])


def test_a_calculated_phase_is_not_a_source_for_a_later_year():
    simulation = data_simulation(months=None)
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), [9.0, 3.0])
    simulation.set_input("household_weight", 2034, [3.0, 1.0])
    # The lower-hash record2 occupies1/4 of the weight: its midpoint is1/8.
    # Record1 occupies the rest: its midpoint is5/8; twelve months gives7.5,1.5.
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2034), [7.5, 1.5])
    simulation.set_input(MONTHS, BASE_YEAR, [5.0, 5.0])
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2034), [5.0, 5.0])


def test_a_nonderived_model_owned_core_input_also_carries():
    simulation = data_simulation(months=None)
    set_model_value(simulation, MONTHS, BASE_YEAR, np.array([5.0, 5.0]))
    assert is_model_value(simulation, MONTHS, period_(BASE_YEAR), np.array([5.0, 5.0]))
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), [5.0, 5.0])


def test_without_stored_months_the_existing_weighted_draw_remains():
    simulation = data_simulation(months=None)
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), [9.0, 3.0])
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2040), [9.0, 3.0])


def test_an_economic_assumptions_scenario_keeps_the_stored_phase():
    simulation = Simulation(dataset=observed_year(), scenario=no_economic_assumptions)
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), [5.0, 5.0])


@pytest.mark.parametrize("stored", [None, 5.0])
def test_situations_keep_their_existing_middle_of_year_default(stored):
    person = {"age": {BASE_YEAR: 82}}
    if stored is not None:
        person[MONTHS] = {BASE_YEAR: stored}
    simulation = Simulation(
        situation={
            "people": {"person": person},
            "benunits": {"benunit": {"members": ["person"]}},
            "households": {"household": {"members": ["person"]}},
        }
    )
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), [6.0])
    np.testing.assert_array_equal(
        simulation.calculate("date_of_birth", 2033), [19510406]
    )


@pytest.mark.parametrize("from_data", [False, True])
def test_fractional_age_keeps_its_exact_birth_date(from_data):
    if from_data:
        simulation = data_simulation(years=[observed_year(months=5.0, age=82.25)])
        expected_phase = [5.0, 5.0]
    else:
        simulation = Simulation(
            situation={
                "people": {"person": {"age": {BASE_YEAR: 82.25}}},
                "benunits": {"benunit": {"members": ["person"]}},
                "households": {"household": {"members": ["person"]}},
            }
        )
        expected_phase = [3.0]
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), expected_phase)
    np.testing.assert_array_equal(
        simulation.calculate("date_of_birth", 2033), [19510706] * len(expected_phase)
    )


class NeutralizedBirthday(Reform):
    def apply(self):
        self.neutralize_variable(MONTHS)


class ReplacedBirthdayFormula(Reform):
    def apply(self):
        class months_since_last_birthday(Variable):
            def formula(person, period, parameters):
                return np.full(person.count, 2.0)

        self.update_variable(months_since_last_birthday)


def doubled_output(simulation, variable_name, period):
    return 2 * simulation.calculate(variable_name, period)


class CustomBirthdayOutput(Reform):
    def apply(self):
        class months_since_last_birthday(Variable):
            calculate_output = doubled_output

        self.update_variable(months_since_last_birthday)


class IndexedBirthday(Reform):
    def apply(self):
        class months_since_last_birthday(Variable):
            uprating = CPI

        self.update_variable(months_since_last_birthday)


def test_a_neutralized_birthday_keeps_its_default():
    simulation = data_simulation(reform=NeutralizedBirthday)
    assert simulation.tax_benefit_system.get_variable(MONTHS).is_neutralized
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), [6.0, 6.0])


def test_a_replacement_formula_keeps_its_own_answer():
    simulation = data_simulation(reform=ReplacedBirthdayFormula)
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), [2.0, 2.0])


def test_a_custom_output_retaining_the_native_formula_keeps_its_draw():
    simulation = data_simulation(reform=CustomBirthdayOutput)
    assert (
        simulation.tax_benefit_system.get_variable(MONTHS).calculate_output is not None
    )
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), [9.0, 3.0])
    np.testing.assert_array_equal(
        simulation.calculate_output(MONTHS, 2033), [18.0, 6.0]
    )


def test_disabling_automatic_carry_over_keeps_the_native_formula(monkeypatch):
    simulation = data_simulation(
        years=[observed_year(), observed_year(2033, months=None)]
    )
    # Current-year ids/weights/age remain observations while cross-year carry is off.
    monkeypatch.setattr(
        simulation.tax_benefit_system, "auto_carry_over_input_variables", False
    )
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), [9.0, 3.0])


def test_an_index_reform_retaining_the_native_formula_keeps_its_draw():
    simulation = data_simulation(reform=IndexedBirthday)
    index = simulation.tax_benefit_system.parameters.get_child(CPI)
    ratio = float(index(2033)) / float(index(BASE_YEAR))
    assert ratio > 0
    assert ratio != pytest.approx(1.0)
    # The supplied5 would be indexed after a None result; the native formula wins.
    assert not np.array_equal(np.array([5.0, 5.0]) * ratio, [9.0, 3.0])
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2033), [9.0, 3.0])


def test_none_formula_carries_stored_months_past_the_projected_horizon():
    from policyengine_uk.utils.data_source import built_from_data

    simulation = Simulation(dataset=observed_year(year=2025, months=5.0))
    requested = period_(2040)
    system = simulation.tax_benefit_system
    variable = system.get_variable(MONTHS)
    population = simulation.get_variable_population(MONTHS)
    holder = population.get_holder(MONTHS)
    branch = simulation.branch_name

    assert built_from_data(simulation)
    assert system.auto_carry_over_input_variables
    assert variable.calculate_output is None
    assert variable.uprating is None
    assert requested.start.year > max(simulation.dataset.years)
    assert period_(2025) in holder.get_input_periods(branch)
    np.testing.assert_array_equal(holder.get_array(period_(2025), branch), [5.0, 5.0])
    assert all(
        known.start < requested.start for known in holder.get_known_periods(branch)
    )
    assert holder.get_array(requested, branch) is None

    formula = variable.get_formula(requested)
    assert formula is not None
    assert formula(population, requested, system.parameters) is None
    np.testing.assert_array_equal(simulation.calculate(MONTHS, 2040), [5.0, 5.0])
