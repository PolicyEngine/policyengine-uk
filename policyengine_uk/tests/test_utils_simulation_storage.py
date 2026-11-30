import numpy as np
import pandas as pd
import pytest
from policyengine_core.periods import YEAR, period

from policyengine_uk import Simulation
from policyengine_uk.tests.stored_draw_fixtures import one_person_units_frame
from policyengine_uk.utils.measurement_branches import (
    drop_calculated_years,
    retained_input_variables,
)
from policyengine_uk.utils.stored_draws import (
    DrawSchema,
    StoredDrawError,
    calculation,
    calculation_in_flight,
    check_boolean_input,
    check_draw_answer,
    check_new_draw_input,
    check_option_request,
    has_derived_values,
    input_source,
)
from policyengine_uk.utils.subsample import subsample_simulation
from policyengine_uk.utils.supplied_inputs import (
    calculation_definition,
    copy_model_values,
    copy_other_populations,
    drop_missing_model_values,
    drop_missing_supplied_inputs,
    forget_replaced_model_values,
    is_model_value,
    is_supplied_input,
    keep_population_records,
    model_value_input_records,
    replaces_definition,
    set_model_value,
    supplied_input,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
YEAR_2025 = period(2025)
YEAR_2026 = period(2026)
YEAR_2027 = period(2027)
DRAW = "pip_phase_in_draw"
EARNINGS = "employment_income"
HOURS = "hours_worked"
LOSS = "trading_loss"


def _simulation():
    return Simulation(situation={"people": {"p": {}}})


def _draw_simulation():
    return Simulation(
        dataset=one_person_units_frame(count=2, columns={DRAW: [0.0, 0.75]})
    )


def test_measurement_retains_visible_inputs_and_ignores_stale_or_hidden_records():
    root = _simulation()
    child = root.get_branch("measurement")
    child.input_variables = ["age"]
    child.set_input(EARNINGS, YEAR_2026, [0])
    holder = child.get_holder(HOURS)
    holder.set_input(YEAR_2026, [5], child.branch_name)
    holder.delete_arrays(YEAR_2026, child.branch_name)
    child._user_input_keys.add(("capital_allowances", "sibling", YEAR_2026))
    retained = retained_input_variables(child)
    assert {"age", EARNINGS} <= retained
    assert not {HOURS, "capital_allowances"} & retained


def test_measurement_drops_derived_years_but_keeps_supplied_years_and_other_cache():
    sim = _simulation()
    sim.set_input(HOURS, YEAR_2025, [0])
    sim.set_input(HOURS, YEAR_2027, [30])
    sim.calculate(HOURS, YEAR_2026)
    sim.calculate("age", YEAR_2026)
    assert (HOURS, YEAR_2026) in sim._fast_cache
    drop_calculated_years(sim, [HOURS, HOURS])
    assert sim.get_holder(HOURS).get_array(YEAR_2026) is None
    assert (HOURS, YEAR_2026) not in sim._fast_cache
    assert ("age", YEAR_2026) in sim._fast_cache
    np.testing.assert_array_equal(sim.get_holder(HOURS).get_array(YEAR_2025), [0])
    np.testing.assert_array_equal(sim.get_holder(HOURS).get_array(YEAR_2027), [30])
    before = dict(sim._fast_cache)
    drop_calculated_years(sim, [])
    assert sim._fast_cache == before


def test_draw_schema_names_the_entity_type_and_period():
    schema = DrawSchema("person", float, YEAR)
    assert schema.entity == "person"
    assert schema.value_type is float
    assert schema.definition_period == YEAR


def test_calculation_in_flight_unwinds_nested_calls_after_an_error():
    assert not calculation_in_flight()
    with calculation():
        assert calculation_in_flight()
        with pytest.raises(ValueError, match="test error"):
            with calculation():
                assert calculation_in_flight()
                raise ValueError("test error")
        assert calculation_in_flight()
    assert not calculation_in_flight()


def test_checked_draw_matches_the_source_shape_dtype_and_values():
    sim = _draw_simulation()
    source = input_source(sim.person, DRAW, YEAR_2025)
    correct = np.array([0.0, 0.75], dtype=np.float32)
    check_draw_answer(sim, DRAW, YEAR_2025, source, correct)
    for wrong in (
        correct.astype(np.float64),
        correct[:, None],
        np.array([0.0, 0.5], dtype=np.float32),
    ):
        with pytest.raises(StoredDrawError, match="returned a value"):
            check_draw_answer(sim, DRAW, YEAR_2025, source, wrong)


def test_checked_draw_rejects_a_changed_source_even_for_equal_values():
    sim = _draw_simulation()
    source = input_source(sim.person, DRAW, YEAR_2025)
    value = np.array([0.0, 0.75], dtype=np.float32)
    sim.set_input(DRAW, YEAR_2025, value)
    with pytest.raises(StoredDrawError, match="changed while"):
        check_draw_answer(sim, DRAW, YEAR_2025, source, value)


def test_new_draw_input_rejects_active_calculations_and_cached_derived_values():
    sim = _draw_simulation()
    holder = sim.get_holder(DRAW)
    assert not has_derived_values(holder)
    check_new_draw_input(sim, DRAW)
    with calculation(), pytest.raises(StoredDrawError, match="calculation is running"):
        check_new_draw_input(sim, DRAW)
    holder.put_in_cache(
        np.array([0.0, 0.75], dtype=np.float32),
        YEAR_2026,
        sim.branch_name,
        derived=True,
    )
    assert has_derived_values(holder)
    with pytest.raises(StoredDrawError, match="after the simulation has calculated"):
        check_new_draw_input(sim, DRAW)
    holder.delete_arrays(YEAR_2026, sim.branch_name)
    assert not has_derived_values(holder)
    check_new_draw_input(sim, DRAW)


@pytest.mark.parametrize(
    "method", ["calculate_add", "calculate_divide", "calculate_output"]
)
def test_stored_draws_reject_calculation_options(method):
    with pytest.raises(StoredDrawError, match=method):
        check_option_request(None, DRAW, method)


@pytest.mark.parametrize(
    "values",
    [
        [],
        [True, False],
        np.array([0, 1], dtype=np.int8),
        np.array([True, 0, False, 1], dtype=object),
        pd.array([True], dtype="boolean"),
    ],
)
def test_boolean_storage_accepts_booleans_and_binary_integers(values):
    check_boolean_input("would_claim_student_loan", values)


@pytest.mark.parametrize(
    "values",
    [
        [0.0, 1.0],
        [0, -1, 2],
        ["True"],
        [None],
        pd.array([True, pd.NA], dtype="boolean"),
    ],
)
def test_boolean_storage_rejects_missing_and_other_values(values):
    with pytest.raises(StoredDrawError, match="takes booleans or the integers 0 and 1"):
        check_boolean_input("would_claim_student_loan", values)


def test_subsampling_keeps_the_only_positive_weight_household():
    sim = Simulation(
        dataset=one_person_units_frame(
            columns={"household_weight": [0, 4, 0], "age": [30, 40, 50]},
        )
    )
    assert subsample_simulation(sim, n=2, seed=4, time_period=YEAR_2025) is sim
    assert sim.household.ids.tolist() == [2]
    np.testing.assert_array_equal(sim.calculate("age", YEAR_2025), [40])
    np.testing.assert_array_equal(sim.calculate("household_weight", YEAR_2025), [4])


def test_subsampling_rejects_a_simulation_built_from_a_situation():
    with pytest.raises(ValueError, match="built from a dataset"):
        subsample_simulation(_simulation(), n=1)


def test_calculation_definition_uses_formula_code_and_ignores_descriptions():
    sim = _simulation()
    variable = sim.tax_benefit_system.get_variable("child_benefit")
    from_period = calculation_definition(variable, YEAR_2025)
    assert from_period["formula"] is variable.get_formula(YEAR_2025).__code__
    assert from_period["entity"] == "benunit"
    assert "label" not in from_period
    assert "formulas" not in from_period
    assert from_period["definition_period"] == YEAR
    assert (
        calculation_definition(
            sim.tax_benefit_system.get_variable(EARNINGS), YEAR_2025
        )["formula"]
        is None
    )


def test_definition_replacement_distinguishes_supplied_calculated_and_neutralised():
    sim = _simulation()
    name = "pension_credit"
    variable_class = type(sim.tax_benefit_system.get_variable(name))
    sim.calculate(name, YEAR_2025)
    assert not replaces_definition(sim.benunit, variable_class, YEAR_2025)
    sim.set_input(name, YEAR_2025, [0])
    assert replaces_definition(sim.benunit, variable_class, YEAR_2025)
    assert not replaces_definition(sim.benunit, variable_class, YEAR_2026)
    sim.tax_benefit_system.neutralize_variable(name)
    assert replaces_definition(sim.benunit, variable_class, YEAR_2026)


def test_is_supplied_input_checks_the_stored_period_and_value():
    sim = _simulation()
    sim.set_input(LOSS, YEAR_2025, [0])
    assert is_supplied_input(sim.person, LOSS, YEAR_2025, [0])
    assert not is_supplied_input(sim.person, LOSS, YEAR_2025, [1])
    carried = sim.calculate(LOSS, YEAR_2026)
    assert not is_supplied_input(sim.person, LOSS, YEAR_2026, carried)
    set_model_value(sim, LOSS, YEAR_2027, [30])
    assert not is_supplied_input(sim.person, LOSS, YEAR_2027, [30])


def test_input_records_remove_only_the_model_values_that_were_replaced():
    sim = _simulation()
    assert model_value_input_records(sim, LOSS) == {}
    set_model_value(sim, LOSS, YEAR_2025, [0])
    set_model_value(sim, LOSS, YEAR_2026, [5])
    before = model_value_input_records(sim, LOSS)
    assert set(before) == {
        (LOSS, sim.branch_name, YEAR_2025),
        (LOSS, sim.branch_name, YEAR_2026),
    }
    sim.get_holder(LOSS).set_input(YEAR_2025, [0], sim.branch_name)
    forget_replaced_model_values(sim, LOSS, before)
    assert is_supplied_input(sim.person, LOSS, YEAR_2025, [0])
    assert is_model_value(sim, LOSS, YEAR_2026, [5])


def test_dropping_missing_supplied_inputs_preserves_live_and_other_branch_records():
    sim = _simulation()
    sim.set_input(LOSS, YEAR_2025, [0])
    sim.set_input(LOSS, YEAR_2026, [10])
    holder = sim.get_holder(LOSS)
    holder.delete_arrays(YEAR_2025, sim.branch_name)
    dead = (LOSS, sim.branch_name, YEAR_2025)
    live = (LOSS, sim.branch_name, YEAR_2026)
    sibling = (LOSS, "sibling", YEAR_2025)
    sim._user_input_keys.update({dead, sibling})
    drop_missing_supplied_inputs(sim, LOSS)
    assert dead not in sim._user_input_keys
    assert {live, sibling} <= sim._user_input_keys


def test_dropping_missing_model_values_preserves_live_and_other_branch_records():
    sim = _simulation()
    set_model_value(sim, LOSS, YEAR_2025, [0])
    set_model_value(sim, LOSS, YEAR_2026, [10])
    sim.get_holder(LOSS).delete_arrays(YEAR_2025, sim.branch_name)
    dead = (LOSS, sim.branch_name, YEAR_2025)
    live = (LOSS, sim.branch_name, YEAR_2026)
    sibling = (LOSS, "sibling", YEAR_2025)
    sim._model_values[sibling] = np.array([0])
    assert dead in sim._model_values
    drop_missing_model_values(sim, LOSS)
    assert dead not in sim._model_values
    assert {live, sibling} <= sim._model_values.keys()


def test_adopting_foreign_populations_keeps_inputs_and_model_values_but_drops_calculations():
    donor = _simulation()
    donor.set_input(LOSS, YEAR_2025, [10])
    set_model_value(donor, LOSS, YEAR_2026, [15])
    donor.calculate(LOSS, YEAR_2027)
    recipient = _simulation()
    recipient.set_input(EARNINGS, YEAR_2025, [100])
    populations, records = copy_other_populations(recipient, donor.populations)
    assert populations["person"] is not donor.person
    holder = populations["person"].get_holder(LOSS)
    assert holder is not donor.get_holder(LOSS)
    assert holder.simulation is recipient
    recipient.populations = populations
    keep_population_records(recipient, records)
    np.testing.assert_array_equal(
        supplied_input(populations["person"], LOSS, YEAR_2025), [10]
    )
    assert is_model_value(recipient, LOSS, YEAR_2026, [15])
    assert holder.get_array(YEAR_2027) is None
    assert donor.get_holder(LOSS).get_array(YEAR_2027) is not None
    assert (
        EARNINGS,
        recipient.branch_name,
        YEAR_2025,
    ) not in recipient._user_input_keys


def test_copying_model_values_gives_each_simulation_its_own_record():
    sim = _simulation()
    clone = sim.clone()
    set_model_value(sim, LOSS, YEAR_2025, [0])
    copy_model_values(sim, clone)
    key = (LOSS, sim.branch_name, YEAR_2025)
    np.testing.assert_array_equal(clone._model_values.pop(key), [0])
    assert key in sim._model_values
