"""Stored ordinary transfers on synthetic records, including failed input handlers."""

from types import SimpleNamespace

import numpy as np
import pytest
from policyengine_core.data_storage import OnDiskStorage
from policyengine_core.errors import VariableNotFoundError
from policyengine_core.holders.helpers import (
    get_stored_array,
    set_input_divide_by_period,
)
from policyengine_core.periods import DAY, ETERNITY, MONTH, YEAR, period

from policyengine_uk import Simulation
from policyengine_uk.model_api import Household, Person, Variable
from policyengine_uk.utils.supplied_inputs import is_model_value, set_model_value


pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

DONOR = "move_test_donor"
TARGET = "move_test_target"
OTHER = "move_test_other"


def make_simulation(*, donor=None, target=None):
    """Use real holders with small variables isolated from constructor modifiers."""
    simulation = Simulation(situation={"age": 45})
    for name, changes in (
        (DONOR, donor or {}),
        (TARGET, target or {}),
        (OTHER, {}),
    ):
        attributes = {
            "value_type": float,
            "entity": Person,
            "definition_period": YEAR,
            "label": name,
        }
        attributes.update(changes)
        simulation.tax_benefit_system.add_variable(type(name, (Variable,), attributes))
        # Core clears DAY handlers at construction; a reform can configure the
        # registered variable afterwards. Exercise that real holder protocol.
        if attributes["definition_period"] == DAY and "set_input" in changes:
            simulation.tax_benefit_system.get_variable(name).set_input = changes[
                "set_input"
            ]
    return simulation


def stored(simulation, name, requested, branch="default"):
    return get_stored_array(simulation.get_holder(name), period(requested), branch)


def assert_stored(simulation, name, requested, expected, branch="default"):
    actual = stored(simulation, name, requested, branch)
    if expected is None:
        assert actual is None
    else:
        np.testing.assert_array_equal(actual, [expected])


def preserve_period(holder, requested, amount):
    holder._set(requested, amount)


def disk_inputs(simulation, tmp_path, values):
    holder = simulation.get_holder(DONOR)
    holder._disk_storage = OnDiskStorage(str(tmp_path), preserve_storage_dir=True)
    holder._on_disk_storable = True
    simulation.memory_config = SimpleNamespace(max_memory_occupation_pc=-1)
    for requested, amount in values:
        simulation.set_input(DONOR, requested, [amount])
    holder._on_disk_storable = False
    simulation.memory_config = None
    return holder


@pytest.mark.parametrize("long_first", [False, True])
def test_native_employment_preserves_annual_and_two_year_inputs(long_first):
    simulation = Simulation(situation={"age": 45})
    values = [(period(2026), 120), (period("year:2026:2"), 450)]
    if long_first:
        values.reverse()
    for requested, amount in values:
        simulation.set_input("employment_income", requested, [amount])

    simulation.move_values("employment_income", "employment_income_before_lsr")

    for requested, amount in values:
        assert_stored(simulation, "employment_income", requested, None)
        assert_stored(simulation, "employment_income_before_lsr", requested, amount)
    np.testing.assert_array_equal(
        simulation.calculate("employment_income", 2026), [120]
    )


@pytest.mark.parametrize("long_first", [False, True])
def test_monthly_handler_keeps_known_year_and_divides_only_residual(long_first):
    simulation = make_simulation(
        target={"definition_period": MONTH, "set_input": set_input_divide_by_period}
    )
    values = [(period(2026), 120), (period("year:2026:2"), 450)]
    if long_first:
        values.reverse()
    for requested, amount in values:
        simulation.set_input(DONOR, requested, [amount])

    simulation.move_values(DONOR, TARGET)

    np.testing.assert_array_equal(
        simulation.calculate(TARGET, 2026, map_to="person"), [120]
    )
    np.testing.assert_array_equal(
        simulation.calculate(TARGET, 2027, map_to="person"), [330]
    )
    assert_stored(simulation, TARGET, "2026-01", 10)
    assert_stored(simulation, TARGET, "2027-01", 27.5)
    for requested, _ in values:
        assert_stored(simulation, DONOR, requested, None)


@pytest.mark.parametrize(
    "default_input,named_input", [(120, None), (None, 9), (120, 9)]
)
def test_default_and_named_slots_are_distinct(default_input, named_input):
    root = make_simulation()
    if default_input is not None:
        root.set_input(DONOR, 2026, [default_input])
    review = root.get_branch("review")
    if named_input is not None:
        review.set_input(DONOR, 2026, [named_input])

    root.move_values(DONOR, TARGET)

    for simulation in (root, review):
        assert_stored(simulation, DONOR, 2026, None)
        assert_stored(simulation, TARGET, 2026, default_input, simulation.branch_name)
    assert_stored(review, DONOR, 2026, named_input, "review")
    if named_input is not None:
        assert (DONOR, "review", period(2026)) in review._user_input_keys


def test_siblings_transfer_their_own_default_snapshots():
    root = make_simulation()
    root.set_input(DONOR, 2026, [120])
    first = root.get_branch("first")
    root.set_input(DONOR, 2026, [240])
    second = root.get_branch("second")
    first.set_input(DONOR, 2026, [9])

    root.move_values(DONOR, TARGET)

    for simulation, amount in ((first, 120), (second, 240), (root, 240)):
        assert_stored(simulation, TARGET, 2026, amount, simulation.branch_name)
        assert_stored(simulation, DONOR, 2026, None)
    assert_stored(first, DONOR, 2026, 9, "first")


def test_invoking_nested_branch_moves_only_it_and_immediate_registered_children():
    root = make_simulation()
    root.set_input(DONOR, 2026, [120])
    caller = root.get_branch("caller")
    sibling = root.get_branch("sibling")
    child = caller.get_branch("child")
    deeper = child.get_branch("deeper")

    caller.move_values(DONOR, TARGET)

    for simulation in (caller, child):
        assert_stored(simulation, TARGET, 2026, 120, simulation.branch_name)
        assert_stored(simulation, DONOR, 2026, None)
    for simulation in (root, sibling, deeper):
        assert_stored(simulation, DONOR, 2026, 120)
        assert_stored(simulation, TARGET, 2026, None, simulation.branch_name)


def test_registered_aliases_are_deduplicated_and_self_is_processed_last():
    calls = []

    def accept(holder, requested, amount):
        calls.append(holder.simulation)
        holder._set(requested, amount)

    root = make_simulation(target={"definition_period": DAY, "set_input": accept})
    root.set_input(DONOR, 2026, [120])
    first = root.get_branch("first")
    second = root.get_branch("second")
    root.branches = {
        "self-first": root,
        "first": first,
        "first-again": first,
        "second": second,
    }

    root.move_values(DONOR, TARGET)

    assert len(calls) == 3
    assert all(
        actual is expected for actual, expected in zip(calls, (first, second, root))
    )


def test_neutralised_donor_moves_physical_value_instead_of_default():
    simulation = make_simulation()
    simulation.set_input(DONOR, 2026, [120])
    simulation.tax_benefit_system.neutralize_variable(DONOR)
    assert_stored(simulation, DONOR, 2026, 120)

    simulation.move_values(DONOR, TARGET)

    assert_stored(simulation, TARGET, 2026, 120)
    assert_stored(simulation, DONOR, 2026, None)


def test_empty_donor_does_not_evaluate_formula_or_call_recipient():
    def forbidden(*args):
        raise AssertionError("an absent physical donor must not be evaluated")

    simulation = make_simulation(
        donor={"formula": forbidden},
        target={"definition_period": DAY, "set_input": forbidden},
    )

    simulation.move_values(DONOR, TARGET)

    assert simulation.get_holder(DONOR).get_known_periods() == []
    assert simulation.get_holder(TARGET).get_known_periods() == []


def test_snapshot_survives_recipient_dependency_invalidation():
    def formula(person, requested):
        return person(TARGET, 2025) + 100

    root = make_simulation(donor={"formula": formula})
    root.set_input(TARGET, 2025, [10])
    root.set_input(DONOR, 2025, [100])
    np.testing.assert_array_equal(root.calculate(DONOR, 2026), [110])
    review = root.get_branch("review")

    root.move_values(DONOR, TARGET)

    for simulation in (review, root):
        assert_stored(simulation, TARGET, 2025, 100, simulation.branch_name)
        assert_stored(simulation, TARGET, 2026, 110, simulation.branch_name)


def test_every_simulation_is_snapshotted_before_first_recipient_write():
    root = None
    calls = []

    def accept(holder, requested, amount):
        calls.append(holder.simulation)
        if len(calls) == 1:
            root.set_input(DONOR, 2026, [999])
        holder._set(requested, amount)

    root = make_simulation(target={"definition_period": DAY, "set_input": accept})
    root.set_input(DONOR, 2026, [120])
    child = root.get_branch("child")

    root.move_values(DONOR, TARGET)

    assert calls[0] is child
    assert_stored(child, TARGET, 2026, 120, "child")
    assert_stored(root, TARGET, 2026, 120)


def test_handler_exception_preserves_supplied_donor():
    def reject(holder, requested, amount):
        raise RuntimeError("recipient rejected input")

    simulation = make_simulation(target={"definition_period": DAY, "set_input": reject})
    simulation.set_input(DONOR, 2026, [120])

    with pytest.raises(RuntimeError, match="recipient rejected"):
        simulation.move_values(DONOR, TARGET)

    assert_stored(simulation, DONOR, 2026, 120)
    assert (DONOR, "default", period(2026)) in simulation._user_input_keys


def test_partial_handler_failure_keeps_actual_target_and_unfinished_supplied_donors():
    def partial(holder, requested, amount):
        if requested == period(2025):
            set_input_divide_by_period(holder, requested, amount)
            return
        holder.set_input(requested.first_month, amount)
        raise RuntimeError("after first month")

    simulation = make_simulation(
        target={"definition_period": MONTH, "set_input": partial}
    )
    for year, amount in ((2027, 300), (2026, 240), (2025, 120)):
        simulation.set_input(DONOR, year, [amount])

    with pytest.raises(RuntimeError, match="after first month"):
        simulation.move_values(DONOR, TARGET)

    assert_stored(simulation, DONOR, 2025, None)
    assert_stored(simulation, DONOR, 2026, 240)
    assert_stored(simulation, DONOR, 2027, 300)
    assert_stored(simulation, TARGET, "2025-01", 10)
    assert_stored(simulation, TARGET, "2026-01", 240)
    assert_stored(simulation, TARGET, "2027-01", None)
    assert (TARGET, "default", period("2026-01")) in simulation._user_input_keys


@pytest.mark.parametrize(
    "mode",
    [
        "no-store",
        "old-target",
        "wrong-variable",
        "wrong-branch",
        "delete",
        "cache-only",
        "overwrite-cache",
    ],
)
def test_successful_return_requires_a_new_surviving_replayable_target_store(mode):
    def misleading(holder, requested, amount):
        if mode in ("no-store", "old-target"):
            return
        if mode == "wrong-variable":
            holder.simulation.get_holder(OTHER)._set(requested, amount)
            return
        if mode == "wrong-branch":
            holder._set(requested, amount, branch_name="elsewhere")
            return
        holder._set(requested, amount)
        if mode == "overwrite-cache":
            # A historical replay key survives a cache overwrite of its input.
            key = (TARGET, holder.simulation.branch_name, requested)
            assert key in holder.simulation._user_input_keys
            holder.put_in_cache(
                amount, requested, holder.simulation.branch_name, derived=False
            )
            assert key in holder.simulation._user_input_keys
            assert not holder._stores_user_input(
                requested, holder.simulation.branch_name
            )
            return
        holder.delete_arrays(requested, holder.simulation.branch_name)
        if mode == "cache-only":
            holder.put_in_cache(
                amount, requested, holder.simulation.branch_name, derived=False
            )

    simulation = make_simulation(
        target={"definition_period": DAY, "set_input": misleading}
    )
    simulation.set_input(DONOR, 2026, [120])
    if mode == "old-target":
        simulation.set_input(TARGET, "2026-01-01", [5])

    with pytest.raises(ValueError):
        simulation.move_values(DONOR, TARGET)

    assert_stored(simulation, DONOR, 2026, 120)
    assert (DONOR, "default", period(2026)) in simulation._user_input_keys
    if mode == "wrong-variable":
        assert_stored(simulation, OTHER, 2026, 120)
    elif mode == "wrong-branch":
        assert_stored(simulation, TARGET, 2026, 120, "elsewhere")
    elif mode == "cache-only":
        assert_stored(simulation, TARGET, 2026, 120)
        assert (TARGET, "default", period(2026)) not in simulation._user_input_keys
    elif mode == "overwrite-cache":
        assert_stored(simulation, TARGET, 2026, 120)
        assert not simulation.get_holder(TARGET)._stores_user_input(
            period(2026), "default"
        )
        assert (TARGET, "default", period(2026)) in simulation._user_input_keys


@pytest.mark.parametrize("amount", [0, 120])
def test_live_custom_transformation_is_an_accepted_input(amount):
    def transform(holder, requested, values):
        holder._set(requested, np.asarray(values) * 2)

    simulation = make_simulation(
        target={"definition_period": DAY, "set_input": transform}
    )
    simulation.set_input(DONOR, 2026, [amount])

    simulation.move_values(DONOR, TARGET)

    assert_stored(simulation, DONOR, 2026, None)
    assert_stored(simulation, TARGET, 2026, amount * 2)
    assert simulation.get_holder(TARGET)._stores_user_input(period(2026), "default")


def test_mutating_handler_receives_detached_amounts_in_each_simulation():
    def mutate(holder, requested, amount):
        amount += 7
        # A handler's mutation of its argument must not mutate any donor slot.
        assert_stored(holder.simulation, DONOR, requested, 120)
        holder._set(requested, amount)

    root = make_simulation(target={"definition_period": DAY, "set_input": mutate})
    root.set_input(DONOR, 2026, [120])
    child = root.get_branch("child")

    root.move_values(DONOR, TARGET)

    for simulation in (child, root):
        assert_stored(simulation, TARGET, 2026, 127, simulation.branch_name)
        assert_stored(simulation, DONOR, 2026, None)


def test_memory_precedes_shadowed_disk_and_duplicate_period_is_moved_once(tmp_path):
    calls = []

    def accept(holder, requested, amount):
        calls.append(requested)
        holder._set(requested, amount)

    simulation = make_simulation(target={"definition_period": DAY, "set_input": accept})
    holder = disk_inputs(simulation, tmp_path, [(2026, 90)])
    simulation.set_input(DONOR, 2026, [120])
    holder.set_input(2026, [9], branch_name="named")
    assert len(holder.get_known_periods()) > 1

    simulation.move_values(DONOR, TARGET)

    assert calls == [period(2026)]
    assert_stored(simulation, TARGET, 2026, 120)
    assert_stored(simulation, DONOR, 2026, None)
    assert holder._disk_storage.get(period(2026), "default") is None
    assert_stored(simulation, DONOR, 2026, 9, "named")


def test_disk_snapshot_survives_later_live_donor_replacement(tmp_path):
    calls = []

    def accept(holder, requested, amount):
        calls.append(requested)
        if len(calls) == 1:
            holder.simulation.set_input(DONOR, 2026, [999])
        holder._set(requested, amount)

    simulation = make_simulation(target={"definition_period": DAY, "set_input": accept})
    disk_inputs(simulation, tmp_path, [(2026, 200), (2025, 100)])

    simulation.move_values(DONOR, TARGET)

    assert_stored(simulation, TARGET, 2025, 100)
    assert_stored(simulation, TARGET, 2026, 200)


def test_same_variable_is_a_no_op():
    simulation = make_simulation()
    simulation.set_input(DONOR, 2026, [120])
    before = set(simulation._user_input_keys)

    simulation.move_values(DONOR, DONOR)

    assert_stored(simulation, DONOR, 2026, 120)
    assert simulation._user_input_keys == before


@pytest.mark.parametrize("missing", ["donor", "target"])
def test_unknown_variable_is_rejected_before_stored_values_change(missing):
    simulation = make_simulation()
    simulation.set_input(DONOR, 2026, [120])

    with pytest.raises((VariableNotFoundError, ValueError)):
        simulation.move_values(
            "absent_move_variable" if missing == "donor" else DONOR,
            "absent_move_variable" if missing == "target" else TARGET,
        )

    assert_stored(simulation, DONOR, 2026, 120)
    assert_stored(simulation, TARGET, 2026, None)


def test_different_entities_are_rejected_before_transfer():
    simulation = make_simulation(target={"entity": Household})
    simulation.set_input(DONOR, 2026, [120])

    with pytest.raises(ValueError):
        simulation.move_values(DONOR, TARGET)

    assert_stored(simulation, DONOR, 2026, 120)
    assert_stored(simulation, TARGET, 2026, None)


def test_all_registered_simulations_are_validated_before_any_transfer():
    root = make_simulation()
    root.set_input(DONOR, 2026, [120])
    first = root.get_branch("first")
    invalid = root.get_branch("invalid", clone_system=True)
    invalid.tax_benefit_system.variables = dict(invalid.tax_benefit_system.variables)
    del invalid.tax_benefit_system.variables[TARGET]

    with pytest.raises((VariableNotFoundError, ValueError)):
        root.move_values(DONOR, TARGET)

    for simulation in (root, first, invalid):
        assert_stored(simulation, DONOR, 2026, 120)
    for simulation in (root, first):
        assert_stored(simulation, TARGET, 2026, None, simulation.branch_name)


@pytest.mark.parametrize("reason", ["neutralised", "ended"])
def test_ignored_target_is_preflighted_before_any_donor_is_deleted(reason):
    simulation = make_simulation(
        target={"end": "2025-12-31"} if reason == "ended" else {}
    )
    simulation.set_input(DONOR, 2025, [100])
    simulation.set_input(DONOR, 2026, [120])
    if reason == "neutralised":
        simulation.tax_benefit_system.neutralize_variable(TARGET)

    with pytest.raises(ValueError):
        simulation.move_values(DONOR, TARGET)

    for year, amount in ((2025, 100), (2026, 120)):
        assert_stored(simulation, DONOR, year, amount)
        assert_stored(simulation, TARGET, year, None)


def test_end_guard_uses_input_start_not_the_end_of_its_span():
    simulation = make_simulation(target={"end": "2025-12-31"})
    requested = period("year:2025:2")
    simulation.set_input(DONOR, requested, [450])

    simulation.move_values(DONOR, TARGET)

    assert_stored(simulation, DONOR, requested, None)
    assert_stored(simulation, TARGET, requested, 450)


def test_period_sorting_does_not_require_datetime_years():
    simulation = make_simulation()
    short = period(9999)
    long = period("year:9999:2")
    simulation.set_input(DONOR, long, [450])
    simulation.set_input(DONOR, short, [120])

    simulation.move_values(DONOR, TARGET)

    for requested, amount in ((short, 120), (long, 450)):
        assert_stored(simulation, DONOR, requested, None)
        assert_stored(simulation, TARGET, requested, amount)


def test_eternal_source_and_target_are_supported():
    simulation = make_simulation(
        donor={"definition_period": ETERNITY}, target={"definition_period": ETERNITY}
    )
    simulation.set_input(DONOR, ETERNITY, [120])

    simulation.move_values(DONOR, TARGET)

    assert_stored(simulation, DONOR, ETERNITY, None)
    assert_stored(simulation, TARGET, ETERNITY, 120)


def test_finite_group_completes_before_eternal_request_raises():
    def mixed(holder, requested, amount):
        holder._set(period(ETERNITY), np.asarray(amount) + 1)
        holder._set(requested, amount)

    simulation = make_simulation(donor={"definition_period": MONTH, "set_input": mixed})
    simulation.set_input(DONOR, 2026, [120])
    assert_stored(simulation, DONOR, ETERNITY, 121)

    with pytest.raises(ValueError):
        simulation.move_values(DONOR, TARGET)

    assert_stored(simulation, DONOR, 2026, None)
    assert_stored(simulation, TARGET, 2026, 120)
    assert_stored(simulation, DONOR, ETERNITY, 121)


@pytest.mark.parametrize("mode", ["accept", "raise-second", "remove-first"])
def test_equal_extent_group_requires_every_requests_surviving_witness(mode):
    calls = []

    def accept(holder, requested, amount):
        if requested.start.year == 2025:
            holder._set(requested, amount)
            return
        calls.append(requested)
        if len(calls) == 2:
            if mode == "raise-second":
                raise RuntimeError("second alias rejected")
            if mode == "remove-first":
                holder.delete_arrays(calls[0], holder.simulation.branch_name)
        holder._set(requested, amount)

    simulation = make_simulation(
        donor={"set_input": preserve_period},
        target={"definition_period": DAY, "set_input": accept},
    )
    aliases = [(period("year:2026:2"), 450), (period("month:2026-01:24"), 600)]
    assert aliases[0][0].start == aliases[1][0].start
    assert aliases[0][0].stop == aliases[1][0].stop
    for requested, amount in aliases:
        simulation.set_input(DONOR, requested, [amount])
    simulation.set_input(DONOR, 2025, [100])

    if mode == "accept":
        simulation.move_values(DONOR, TARGET)
    elif mode == "raise-second":
        with pytest.raises(RuntimeError, match="second alias"):
            simulation.move_values(DONOR, TARGET)
    else:
        with pytest.raises(ValueError):
            simulation.move_values(DONOR, TARGET)

    assert len(calls) == 2
    assert_stored(simulation, DONOR, 2025, None)
    assert_stored(simulation, TARGET, 2025, 100)
    for requested, amount in aliases:
        assert_stored(
            simulation, DONOR, requested, None if mode == "accept" else amount
        )
        if mode == "accept":
            assert_stored(simulation, TARGET, requested, amount)
    if mode == "raise-second":
        first_amount = dict(aliases)[calls[0]]
        assert_stored(simulation, TARGET, calls[0], first_amount)
    elif mode == "remove-first":
        assert_stored(simulation, TARGET, calls[0], None)
        assert_stored(simulation, TARGET, calls[1], dict(aliases)[calls[1]])


def test_deletion_retires_model_record_before_equal_direct_holder_refill():
    simulation = make_simulation()
    requested = period(2026)
    set_model_value(simulation, DONOR, requested, [120])
    assert is_model_value(simulation, DONOR, requested, [120])

    simulation.move_values(DONOR, TARGET)

    assert (DONOR, "default", requested) not in simulation._user_input_keys
    assert (DONOR, "default", requested) not in simulation._model_values
    simulation.get_holder(DONOR).set_input(requested, [120])
    assert not is_model_value(simulation, DONOR, requested, [120])
    frame = simulation.to_input_dataframe()
    np.testing.assert_array_equal(frame[f"{DONOR}__2026"], [120])
    np.testing.assert_array_equal(frame[f"{TARGET}__2026"], [120])


def test_native_constructor_moves_employment_pension_and_bus_fare_inputs():
    simulation = Simulation(
        situation={
            "age": 45,
            "employment_income": 12000,
            "employee_pension_contributions": 1200,
            "bus_fare_spending": 360,
        }
    )
    for name, amount in (
        ("employment_income_before_lsr", 12000),
        ("employee_pension_contributions_reported", 1200),
        ("bus_fare_spending_reported", 360),
    ):
        np.testing.assert_array_equal(simulation.calculate(name, 2025), [amount])
    np.testing.assert_array_equal(
        simulation.calculate("employment_income", 2025), [12000]
    )


@pytest.mark.parametrize("neutralised", [False, True])
def test_default_store_snapshot_detaches_physical_default_from_named_slots(neutralised):
    from policyengine_uk.simulation import _snapshot_default_stores

    simulation = make_simulation()
    requested = period(2026)
    named_only = period(2027)
    simulation.set_input(DONOR, requested, [120])
    holder = simulation.get_holder(DONOR)
    holder.set_input(requested, [9], branch_name="named")
    holder.set_input(named_only, [7], branch_name="named")
    if neutralised:
        simulation.tax_benefit_system.neutralize_variable(DONOR)
    # Rebind through Core's native holder API after replacing the definition.
    holder = simulation.get_holder(DONOR)
    assert holder.variable.is_neutralized == neutralised
    assert set(holder.get_known_periods("default")) == {requested}
    np.testing.assert_array_equal(holder._memory_storage.get(requested), [120])
    np.testing.assert_array_equal(holder._memory_storage.get(requested, "named"), [9])
    np.testing.assert_array_equal(holder._memory_storage.get(named_only, "named"), [7])
    registered_before = set(simulation._user_input_keys)

    disk_snapshot, requests = _snapshot_default_stores(holder, [requested])

    assert disk_snapshot is None
    assert len(requests) == 1
    saved_period, saved_amount = requests[0]
    assert saved_period == requested
    np.testing.assert_array_equal(saved_amount, [120])
    assert not np.shares_memory(saved_amount, holder._memory_storage.get(requested))
    saved_amount[0] = 555
    np.testing.assert_array_equal(holder._memory_storage.get(requested), [120])
    np.testing.assert_array_equal(holder._memory_storage.get(requested, "named"), [9])
    np.testing.assert_array_equal(holder._memory_storage.get(named_only, "named"), [7])
    assert set(simulation._user_input_keys) == registered_before


def test_default_store_snapshot_excludes_a_named_only_period():
    from policyengine_uk.simulation import _snapshot_default_stores

    simulation = make_simulation()
    holder = simulation.get_holder(DONOR)
    requested = period(2026)
    holder.set_input(requested, [9], branch_name="named")
    default_periods = holder.get_known_periods("default")
    assert default_periods == []
    np.testing.assert_array_equal(holder._memory_storage.get(requested, "named"), [9])
    assert holder._memory_storage.get(requested, "default") is None

    disk_snapshot, requests = _snapshot_default_stores(holder, default_periods)

    assert disk_snapshot is None
    assert requests == []
    np.testing.assert_array_equal(holder._memory_storage.get(requested, "named"), [9])
    assert holder._memory_storage.get(requested, "default") is None


def test_default_store_snapshot_pins_disk_across_live_replacement_and_memory_shadow(
    tmp_path,
):
    from policyengine_uk.simulation import _snapshot_default_stores

    simulation = make_simulation()
    holder = disk_inputs(simulation, tmp_path, [(2025, 200), (2026, 90)])
    disk_period = period(2025)
    shadowed_period = period(2026)
    simulation.set_input(DONOR, shadowed_period, [120])
    live_disk = holder._disk_storage
    np.testing.assert_array_equal(live_disk.get(disk_period), [200])
    np.testing.assert_array_equal(live_disk.get(shadowed_period), [90])
    np.testing.assert_array_equal(holder._memory_storage.get(shadowed_period), [120])
    assert holder._memory_storage.get(disk_period) is None
    registered_before = set(simulation._user_input_keys)

    disk_snapshot, requests = _snapshot_default_stores(
        holder, [shadowed_period, disk_period]
    )

    assert disk_snapshot is not None
    assert len(requests) == 2
    saved = dict(requests)
    assert set(saved) == {shadowed_period, disk_period}
    np.testing.assert_array_equal(saved[shadowed_period], [120])
    assert saved[disk_period] is None
    np.testing.assert_array_equal(disk_snapshot.get(disk_period, "default"), [200])
    # Real Core storage uses a new file on replacement after its metadata was
    # cloned. The previous snapshot must still name the original200 file.
    live_disk.put(np.array([999], dtype=np.float32), disk_period)
    simulation.set_input(DONOR, shadowed_period, [444])
    np.testing.assert_array_equal(live_disk.get(disk_period, "default"), [999])
    np.testing.assert_array_equal(disk_snapshot.get(disk_period, "default"), [200])
    np.testing.assert_array_equal(saved[shadowed_period], [120])
    np.testing.assert_array_equal(holder._memory_storage.get(shadowed_period), [444])

    later_disk, later_requests = _snapshot_default_stores(
        holder, [shadowed_period, disk_period]
    )
    later = dict(later_requests)
    assert len(later_requests) == 2
    assert set(later) == {shadowed_period, disk_period}
    np.testing.assert_array_equal(later[shadowed_period], [444])
    assert later[disk_period] is None
    np.testing.assert_array_equal(later_disk.get(disk_period, "default"), [999])
    np.testing.assert_array_equal(disk_snapshot.get(disk_period, "default"), [200])
    assert set(simulation._user_input_keys) == registered_before


def test_native_constructor_propagates_partial_recipient_write_exception():
    from copy import copy

    from policyengine_uk.model_api import Scenario

    sentinel = RuntimeError("native constructor partial-move sentinel")
    witnessed = {}
    accepted_calls = []
    constructed_results = []
    requested = period(2025)
    first_month = period("2025-01")
    target_name = "employment_income_before_lsr"

    def store_then_raise(holder, input_period, amount):
        simulation = holder.simulation
        assert simulation is witnessed["configured_simulation"]
        assert holder.variable.name == target_name
        assert input_period == requested
        np.testing.assert_array_equal(amount, [12000])
        assert_stored(simulation, "employment_income", requested, 12000)
        assert_stored(simulation, target_name, first_month, None)
        # Core's builder has supplied-input names already. UK replaces this
        # list only after its constructor transfers finish successfully.
        pre_move_names = simulation.input_variables
        assert isinstance(pre_move_names, list)
        assert "employment_income" in pre_move_names
        assert target_name not in pre_move_names
        witnessed["pre_move_input_variables"] = pre_move_names
        witnessed["pre_move_input_names"] = tuple(pre_move_names)
        current_law = simulation.__dict__.get("_current_law")
        assert current_law is None or (
            not current_law.assigned and current_law.simulation is None
        )
        holder._set(first_month, amount)
        assert_stored(simulation, target_name, first_month, 12000)
        assert_stored(simulation, "employment_income", requested, 12000)
        assert (target_name, "default", first_month) in simulation._user_input_keys
        accepted_calls.append(input_period)
        witnessed["partial_simulation"] = simulation
        raise sentinel

    def configure_before_load(simulation):
        original_system = simulation.tax_benefit_system
        original_variable = original_system.get_variable(target_name)
        assert original_variable.definition_period == YEAR
        # Only this new fault-injection case uses MONTH: Core invokes the
        # custom handler for the constructor's annual input at that boundary.
        local_system = original_system.clone()
        local_system.variables = dict(original_system.variables)
        local_variable = copy(original_variable)
        local_variable.definition_period = MONTH
        local_variable.set_input = store_then_raise
        local_system.variables[target_name] = local_variable
        assert local_system.person_entity is not original_system.person_entity
        assert local_system.person_entity.get_variable(target_name) is local_variable
        simulation.tax_benefit_system = local_system
        witnessed.update(
            configured_simulation=simulation,
            original_system=original_system,
            original_variables=original_system.variables,
            original_variable=original_variable,
            original_handler=original_variable.set_input,
            local_variable=local_variable,
        )
        assert local_system is not original_system
        assert local_variable is not original_variable

    with pytest.raises(
        RuntimeError, match="native constructor partial-move sentinel"
    ) as error:
        constructed_results.append(
            Simulation(
                situation={
                    "people": {
                        "person": {
                            "age": {2025: 45},
                            "employment_income": {2025: 12000},
                        }
                    },
                    "benunits": {"family": {"members": ["person"]}},
                    "households": {"home": {"members": ["person"]}},
                },
                scenario=Scenario(
                    applied_before_data_load=True,
                    simulation_modifier=configure_before_load,
                ),
            )
        )

    assert error.value is sentinel
    assert constructed_results == []
    assert accepted_calls == [requested]
    partial = witnessed["partial_simulation"]
    assert_stored(partial, "employment_income", requested, 12000)
    assert_stored(partial, target_name, first_month, 12000)
    assert_stored(partial, target_name, "2025-02", None)
    assert ("employment_income", "default", requested) in partial._user_input_keys
    assert (target_name, "default", first_month) in partial._user_input_keys
    assert partial.input_variables is witnessed["pre_move_input_variables"]
    assert tuple(partial.input_variables) == witnessed["pre_move_input_names"]
    # Inspect the descriptor's raw state, without building a baseline.
    current_law = partial.__dict__.get("_current_law")
    assert current_law is None or (
        not current_law.assigned and current_law.simulation is None
    )
    original_system = witnessed["original_system"]
    original_variable = witnessed["original_variable"]
    assert original_system.variables is witnessed["original_variables"]
    assert original_system.variables[target_name] is original_variable
    assert original_variable.definition_period == YEAR
    assert original_variable.set_input is witnessed["original_handler"]
    assert witnessed["local_variable"].definition_period == MONTH
