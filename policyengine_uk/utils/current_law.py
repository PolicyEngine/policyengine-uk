"""Read current law for the inputs visible on a simulation or branch."""

from contextlib import contextmanager

import numpy as np

from policyengine_uk.utils.supplied_inputs import (
    _is_model_value,
    _visible_branch_names,
    stored_supplied_value,
)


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
    return entries


def remember_built_inputs(simulation):
    """Copies and branches share this snapshot, including scenario overrides."""
    simulation._built_inputs = {
        key: value.copy() for key, value in _inputs(simulation).items()
    }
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

    before = simulation._built_inputs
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
    for key in changed.keys() & before.keys() & original.keys():
        value = changed[key]
        if np.array_equal(before[key], original[key]):
            continue
        if value.shape == before[key].shape == original[key].shape:
            same = np.asarray(value) == np.asarray(before[key])
            changed[key] = value.copy()
            changed[key][same] = original[key][same]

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
