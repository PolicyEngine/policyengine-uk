"""Reset retained inputs without making later branch edits over-invalidate."""

from collections import Counter

import numpy as np
import pytest

import policyengine_uk.simulation as uk_simulation
from policyengine_core.data_storage.on_disk_storage import OnDiskStorage
from policyengine_core.periods import period
from policyengine_uk import Simulation
from policyengine_uk.model_api import YEAR, Person, Variable


pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

AWARD_YEAR = 2024
TAX = "income_tax_before_winter_fuel_payment_charge"
RAW_COMPONENT = "basic_state_pension"


def native_situation(wages=30000):
    """The married couple in #3049, without eligibility overrides."""
    return {
        "people": {
            "a": {
                "age": {AWARD_YEAR: 70},
                "state_pension_type": {AWARD_YEAR: "BASIC"},
                "state_pension_reported": {AWARD_YEAR: 5200},
            },
            "b": {
                "age": {AWARD_YEAR: 50},
                "employment_income": {AWARD_YEAR: wages},
                "gift_aid": {AWARD_YEAR: 400},
            },
        },
        "benunits": {
            "bu": {
                "members": ["a", "b"],
                "is_married": {AWARD_YEAR: True},
            }
        },
        "households": {"hh": {"members": ["a", "b"]}},
    }


def native_simulation(wages=30000):
    return Simulation(situation=native_situation(wages))


def cash_values(simulation):
    # Start with the issue's final cash calculation; the PC read then uses
    # whatever that calculation actually cached.
    return {
        name: np.asarray(simulation.calculate(name, AWARD_YEAR)).copy()
        for name in ("household_net_income", "pension_credit")
    }


def assert_same_cash(actual, expected):
    for name in expected:
        np.testing.assert_array_equal(actual[name], expected[name], err_msg=name)


@pytest.fixture
def tax_formula_runs(monkeypatch):
    runs = Counter()
    original = uk_simulation.Simulation._run_formula
    variable = uk_simulation.CountryTaxBenefitSystem().variables[
        "pension_credit_income_tax_without_employment_income"
    ]
    namespace = variable.get_formula(AWARD_YEAR).__globals__
    original_zeroed = namespace["income_tax_with_inputs_zeroed"]
    counterfactual_depth = 0

    def in_pc_counterfactual(simulation, calculation_period, variables):
        nonlocal counterfactual_depth
        counterfactual_depth += 1
        try:
            return original_zeroed(simulation, calculation_period, variables)
        finally:
            counterfactual_depth -= 1

    def counted(self, variable, population, calculation_period):
        # Observe actual formula work only while PC's counterfactual runs.
        # The shared temporary branch name also serves other means tests.
        if variable.name == TAX and counterfactual_depth:
            runs[self.branch_name] += 1
        return original(self, variable, population, calculation_period)

    monkeypatch.setitem(
        namespace, "income_tax_with_inputs_zeroed", in_pc_counterfactual
    )
    monkeypatch.setattr(uk_simulation.Simulation, "_run_formula", counted)
    return runs


def measured_cash(simulation, runs):
    runs.clear()
    cash = cash_values(simulation)
    return cash, sum(runs.values())


def cleanup(simulation, action):
    if action == "reset":
        simulation.reset_calculations()
    else:
        simulation.set_input("employment_income", AWARD_YEAR, [0, 30000])


def test_reset_reuses_counterfactual_tax_at_the_cold_work_count(tax_formula_runs):
    simulation = native_simulation()
    cold_cash, cold_count = measured_cash(simulation, tax_formula_runs)
    assert cold_count > 0

    simulation.reset_calculations()
    repeated_cash, repeated_count = measured_cash(simulation, tax_formula_runs)
    fresh_cash, fresh_count = measured_cash(native_simulation(), tax_formula_runs)

    assert_same_cash(repeated_cash, cold_cash)
    assert_same_cash(repeated_cash, fresh_cash)
    assert fresh_count == cold_count
    assert repeated_count == cold_count


def test_equal_external_input_write_reuses_the_cold_tax_work_count(tax_formula_runs):
    simulation = native_simulation()
    cold_cash, cold_count = measured_cash(simulation, tax_formula_runs)
    assert cold_count > 0

    simulation.set_input("employment_income", AWARD_YEAR, [0, 30000])
    repeated_cash, repeated_count = measured_cash(simulation, tax_formula_runs)
    fresh_cash, fresh_count = measured_cash(native_simulation(), tax_formula_runs)

    assert_same_cash(repeated_cash, cold_cash)
    assert_same_cash(repeated_cash, fresh_cash)
    assert fresh_count == cold_count
    assert repeated_count == cold_count


@pytest.mark.parametrize("action", ["reset", "equal_write"])
def test_real_wage_change_after_cleanup_matches_fresh_cash(action):
    simulation = native_simulation()
    original = cash_values(simulation)
    cleanup(simulation, action)

    simulation.set_input("employment_income", AWARD_YEAR, [0, 45000])
    changed = cash_values(simulation)
    assert_same_cash(changed, cash_values(native_simulation(45000)))
    assert not np.array_equal(
        changed["household_net_income"], original["household_net_income"]
    )


@pytest.mark.parametrize("action", ["reset", "equal_write"])
def test_later_branch_edits_invalidate_without_changing_parent_or_sibling(action):
    parent = native_simulation()
    original = cash_values(parent)
    cleanup(parent, action)
    assert_same_cash(cash_values(parent), original)
    sibling = parent.get_branch("unchanged_sibling")
    edited = parent.get_branch("edited_after_cleanup")

    edited.set_input("employment_income", AWARD_YEAR, [0, 45000])
    assert_same_cash(cash_values(edited), cash_values(native_simulation(45000)))
    edited.set_input("employment_income", AWARD_YEAR, [0, 10000])
    assert_same_cash(cash_values(edited), cash_values(native_simulation(10000)))
    assert_same_cash(cash_values(parent), original)
    assert_same_cash(cash_values(sibling), original)


def raw_pension_simulation(storage, tmp_path):
    simulation = Simulation(
        situation={
            "people": {
                "person": {
                    "age": {AWARD_YEAR: 70},
                    "state_pension_type": {AWARD_YEAR: "BASIC"},
                    "state_pension_split_type": {AWARD_YEAR: "BASIC"},
                    "state_pension_reported": {AWARD_YEAR: 5200},
                    "state_pension_flat_share": {AWARD_YEAR: 0},
                    "state_pension_addon_weekly_base": {AWARD_YEAR: 100},
                }
            },
            "benunits": {"bu": {"members": ["person"]}},
            "households": {"hh": {"members": ["person"]}},
        }
    )
    # Establish the actual split decision before writing the raw component.
    # No split-dependent formula may be re-read after that write until reset.
    np.testing.assert_array_equal(
        simulation.calculate("additional_state_pension", AWARD_YEAR), [5200]
    )
    original = simulation.calculate("state_pension", AWARD_YEAR).copy()
    holder = simulation.get_holder(RAW_COMPONENT)
    amount = np.array([5200], dtype=np.float32)
    stored_period = period(AWARD_YEAR)
    holder.put_in_cache(amount, stored_period)
    if storage == "disk":
        # Move the same physical non-derived store, preserving its actual
        # Core sequence number. This neither calls set_input nor adds a key
        # to the UK's replay/export registry.
        sequence = holder._memory_storage._sequence_numbers[f"default:{stored_period}"]
        storage_dir = tmp_path / "basic_state_pension"
        storage_dir.mkdir()
        holder._disk_storage = OnDiskStorage(
            str(storage_dir), preserve_storage_dir=True
        )
        holder._disk_storage.put(amount, stored_period, sequence_number=sequence)
        holder._memory_storage.delete(stored_period)
    return simulation, original


@pytest.mark.parametrize("storage", ["memory", "disk"])
def test_reset_keeps_raw_pension_split_without_promoting_it_to_export(
    storage, tmp_path
):
    simulation, original = raw_pension_simulation(storage, tmp_path)
    holder = simulation.get_holder(RAW_COMPONENT)
    stored_period = period(AWARD_YEAR)
    keys = set(simulation._user_input_keys)
    frame = simulation.to_input_dataframe()
    raw_key = (RAW_COMPONENT, "default", stored_period)

    assert raw_key not in keys
    assert f"{RAW_COMPONENT}__{AWARD_YEAR}" not in frame.columns
    np.testing.assert_array_equal(holder.get_array(stored_period), [5200])

    simulation.reset_calculations()

    # Read the retained store before a formula could recreate its value.
    np.testing.assert_array_equal(holder.get_array(stored_period), [5200])
    assert not holder.is_derived(stored_period)
    assert set(simulation._user_input_keys) == keys
    assert f"{RAW_COMPONENT}__{AWARD_YEAR}" not in (
        simulation.to_input_dataframe().columns
    )
    np.testing.assert_array_equal(
        simulation.calculate("state_pension", AWARD_YEAR), original
    )

    sibling = simulation.get_branch("raw_pension_sibling")
    edited = simulation.get_branch("raw_pension_edited")
    edited.get_holder(RAW_COMPONENT).set_input(
        period(AWARD_YEAR), [7800], edited.branch_name
    )
    np.testing.assert_array_equal(edited.calculate("state_pension", AWARD_YEAR), [7800])
    np.testing.assert_array_equal(
        simulation.calculate("state_pension", AWARD_YEAR), original
    )
    np.testing.assert_array_equal(
        sibling.calculate("state_pension", AWARD_YEAR), original
    )
    assert raw_key not in simulation._user_input_keys


class reset_history_intermediate(Variable):
    label = "Intermediate read before an in-formula reset"
    value_type = float
    entity = Person
    definition_period = YEAR

    def formula(person, period):
        return person("employment_income", period) + 10


class reset_history_active_result(Variable):
    label = "Result retaining an in-flight historical dependency"
    value_type = float
    entity = Person
    definition_period = YEAR

    def formula(person, period):
        simulation = person.simulation
        intermediate = person("reset_history_intermediate", period)
        if not getattr(simulation, "_test_reset_history_cleaned", False):
            simulation._test_reset_history_cleaned = True
            simulation.reset_calculations()
        return intermediate * 2


def test_cleanup_during_formula_preserves_later_dependency_invalidation():
    simulation = Simulation(
        situation={
            "people": {"person": {"employment_income": {AWARD_YEAR: 100}}},
            "benunits": {"bu": {"members": ["person"]}},
            "households": {"hh": {"members": ["person"]}},
        }
    )
    simulation.tax_benefit_system.add_variable(reset_history_intermediate)
    simulation.tax_benefit_system.add_variable(reset_history_active_result)

    np.testing.assert_array_equal(
        simulation.calculate("reset_history_active_result", AWARD_YEAR), [220]
    )
    branch = simulation.get_branch("later_intermediate_input")
    branch.get_holder("reset_history_intermediate").set_input(
        period(AWARD_YEAR), [200], branch.branch_name
    )
    # The intermediate was derived and removed inside the earlier formula.
    # Its historical read still has to invalidate the surviving result.
    np.testing.assert_array_equal(
        branch.calculate("reset_history_active_result", AWARD_YEAR), [400]
    )
    np.testing.assert_array_equal(
        simulation.calculate("reset_history_active_result", AWARD_YEAR), [220]
    )


@pytest.mark.parametrize("storage", ["memory", "disk"])
def test_core_holder_record_inputs_contract_is_available_and_replays_retained_stores(
    storage, tmp_path, monkeypatch
):
    from policyengine_core.holders.holder import Holder

    compatibility_message = (
        "PolicyEngine Core compatibility: Holder._record_inputs must remain "
        "a callable zero-argument replay hook for UK reset-store-history cleanup."
    )
    assert callable(getattr(Holder, "_record_inputs", None)), compatibility_message
    simulation, _ = raw_pension_simulation(storage, tmp_path)
    holder = simulation.get_holder(RAW_COMPONENT)
    record_inputs = getattr(holder, "_record_inputs", None)
    assert callable(record_inputs), compatibility_message

    retained_period = period(AWARD_YEAR)
    derived_period = period(AWARD_YEAR + 1)
    backend = holder._memory_storage if storage == "memory" else holder._disk_storage
    physical_key = (
        f"default:{retained_period}"
        if storage == "memory"
        else f"default_{retained_period}"
    )
    # This independent oracle comes from the fixed physical input's actual
    # sequence, never from _record_inputs() or inputs_since() output.
    expected_sequence = backend._sequence_numbers[physical_key]
    assert expected_sequence > 0
    np.testing.assert_array_equal(holder.get_array(retained_period), [5200])
    assert not holder.is_derived(retained_period)
    assert holder.get_array(derived_period) is None
    backend.put(np.array([999], dtype=np.float32), derived_period, derived=True)
    assert holder.is_derived(derived_period)
    raw_before = holder.get_array(retained_period).copy()
    derived_before = holder.get_array(derived_period).copy()
    sequences_before = backend._sequence_numbers.copy()
    supplied_before = set(simulation._user_input_keys)
    raw_key = (RAW_COMPONENT, "default", retained_period)
    assert raw_key not in supplied_before

    history = simulation._get_store_history()
    history.prune()
    assert history.earliest_dependency(RAW_COMPONENT, retained_period) is None
    assert history.earliest_dependency(RAW_COMPONENT, derived_period) is None
    recorded = []
    native_record_store = holder._record_store

    def record_store(stored_period, sequence_number):
        recorded.append((stored_period, sequence_number))
        return native_record_store(stored_period, sequence_number)

    monkeypatch.setattr(holder, "_record_store", record_store)
    record_inputs()

    assert recorded == [(retained_period, expected_sequence)]
    assert (
        history.earliest_dependency(RAW_COMPONENT, retained_period) == expected_sequence
    )
    assert history.earliest_dependency(RAW_COMPONENT, derived_period) is None
    np.testing.assert_array_equal(holder.get_array(retained_period), raw_before)
    np.testing.assert_array_equal(holder.get_array(derived_period), derived_before)
    np.testing.assert_array_equal(holder.get_array(retained_period), [5200])
    np.testing.assert_array_equal(holder.get_array(derived_period), [999])
    assert not holder.is_derived(retained_period)
    assert holder.is_derived(derived_period)
    assert backend._sequence_numbers == sequences_before
    assert set(simulation._user_input_keys) == supplied_before
