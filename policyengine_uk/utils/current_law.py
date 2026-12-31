"""Read current law for the inputs visible on a simulation or branch."""

from contextlib import contextmanager
from dataclasses import dataclass, replace

import numpy as np
from policyengine_core.periods import period as period_

from policyengine_uk.utils.supplied_inputs import (
    _is_model_value,
    _visible_branch_names,
    stored_supplied_value,
)


@dataclass(frozen=True)
class InputSnapshot:
    # The entries of all households, which every copy and subset shares.
    built: dict
    # For each model response, the household entry it replaced, if any.
    before_response: dict
    # Each entity's rows of ``built`` in a subset. None for all of them.
    rows: dict | None = None


def store_response(simulation, name, year, values):
    """Save the household's entry before dynamics overwrites pay or hours."""
    snapshot = getattr(simulation, "_built_inputs", None)
    if snapshot is None:
        simulation.set_input(name, year, values)
        return
    key = name, period_(year)
    previous = _inputs(simulation).get(key)
    if previous is not None:
        previous = previous.copy()
    simulation.set_input(name, year, values)
    simulation._built_inputs = replace(
        snapshot, before_response={**snapshot.before_response, key: previous}
    )


def forget_response(simulation, key):
    """A later explicit write supplies even a value equal to the response."""
    snapshot = getattr(simulation, "_built_inputs", None)
    if snapshot is not None and key in snapshot.before_response:
        remaining = snapshot.before_response.copy()
        del remaining[key]
        simulation._built_inputs = replace(snapshot, before_response=remaining)


def restrict_snapshot(simulation, positions, *, materialize=False):
    """Cut the comparison to the same rows without changing other copies.

    Many calculations take a subset, and few of them compare entries. So keep
    the rows, and cut the entries only when they are compared. A persistent
    subsample instead owns its entries so the full arrays can be released.
    """
    held = getattr(simulation, "_held_deductions", None)
    if held is not None:
        period, existing, status = held
        kept = positions["benunit"]
        simulation._held_deductions = period, existing[kept], status[kept]
    snapshot = getattr(simulation, "_built_inputs", None)
    if snapshot is None:
        return
    rows = (
        positions
        if snapshot.rows is None
        else {key: snapshot.rows[key][kept] for key, kept in positions.items()}
    )
    simulation._built_inputs = InputSnapshot(
        _take(simulation, snapshot.built, rows) if materialize else snapshot.built,
        _take(simulation, snapshot.before_response, positions),
        None if materialize else rows,
    )


def _take(simulation, entries, rows):
    system = simulation.tax_benefit_system
    return {
        (name, period): (
            None if value is None else value[rows[system.get_variable(name).entity.key]]
        )
        for (name, period), value in entries.items()
    }


def built_inputs(simulation):
    """The entries this simulation's households had when it was built."""
    snapshot = simulation._built_inputs
    if snapshot.rows is None:
        return snapshot.built
    return _take(simulation, snapshot.built, snapshot.rows)


def _inputs(simulation):
    """Stored entries, even when a reform neutralised the variable."""
    entries = {}
    visible = _visible_branch_names(simulation)
    for name, _, period in simulation._user_input_keys:
        holder = simulation.get_holder(name)
        for branch in visible:
            key = name, branch, period
            if key not in simulation._user_input_keys:
                continue
            value = stored_supplied_value(holder, period, branch)
            if value is not None:
                if not _is_model_value(simulation, key, value):
                    entries[name, period] = value
                break
    snapshot = getattr(simulation, "_built_inputs", None)
    if snapshot is not None:
        for key, previous in snapshot.before_response.items():
            if key in entries:
                if previous is None:
                    del entries[key]
                else:
                    entries[key] = previous
    return entries


def remember_built_inputs(simulation):
    """Copies and branches share this snapshot, including scenario overrides.

    It keeps the stored arrays themselves. A later entry stores a new array, and
    a second copy of every year of a survey doesn't fit into memory.
    """
    simulation._built_inputs = InputSnapshot(_inputs(simulation), {})
    simulation._inputs_may_differ = False


@contextmanager
def current_law_at_inputs(simulation, baseline):
    """Keep current law's rules, changing only the household entries that differ.

    The baseline can be shared by clones and named branches. Never edit it,
    and discard its cached calculations on the temporary copy before reading.
    """
    if not getattr(simulation, "_inputs_may_differ", False):
        yield baseline
        return

    before = built_inputs(simulation)
    # Current law doesn't have the inputs that a reform adds.
    known = baseline.tax_benefit_system.variables
    now = _inputs(simulation)
    deleted = {key for key in before.keys() - now.keys() if key[0] in known}
    changed = {
        key: value
        for key, value in now.items()
        if key[0] in known
        and (key not in before or not np.array_equal(value, before[key]))
    }
    if not deleted and not changed:
        yield baseline
        return

    # One replacement array can mix edits with unchanged reform amounts.
    # Leave the unedited families at their own current-law amounts.
    original = _inputs(baseline)
    for key in changed.keys() & before.keys():
        value = changed[key]
        if value.shape != before[key].shape:
            continue
        same = np.asarray(value) == np.asarray(before[key])
        if not same.any():
            continue
        # A modifier can store a value that current law calculates.
        current = original.get(key)
        if current is None:
            current = np.asarray(baseline.calculate(*key))
        if current.shape == value.shape and not np.array_equal(before[key], current):
            changed[key] = value.copy()
            changed[key][same] = current[same]

    name = "current_inputs"
    while name in baseline.branches or name == baseline.branch_name:
        name += "_"
    with baseline.temporary_branch(name) as branch:
        for variable, period in deleted:
            branch.delete_arrays(variable, period)
        for (variable, period), value in changed.items():
            # Replay already validated arrays in their stored periods.
            branch.get_holder(variable).set_input(period, value, branch.branch_name)
        branch.drop_computed_arrays()
        yield branch
