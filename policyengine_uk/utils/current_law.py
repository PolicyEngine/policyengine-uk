"""Read current law for the inputs visible on a simulation or branch."""

from contextlib import contextmanager

import numpy as np

from policyengine_uk.utils.supplied_inputs import _supplied_value


def _inputs(simulation):
    """Visible household entries, excluding calculations and scenario values."""
    entries = {}
    for name, _, period in simulation._user_input_keys:
        population = simulation.get_variable_population(name)
        value = _supplied_value(population, name, period)
        if value is not None:
            entries[name, period] = value
    return entries


@contextmanager
def current_law_at_inputs(simulation, baseline):
    """Keep current law's rules, changing only the household entries that differ.

    The baseline can be shared by clones and named branches. Never edit it,
    and discard its cached calculations on the temporary copy before reading.
    """
    if not getattr(simulation, "_inputs_may_differ", False):
        yield baseline
        return

    before = _inputs(baseline)
    # Current law doesn't have the inputs that a reform adds.
    known = baseline.tax_benefit_system.variables
    now = {key: value for key, value in _inputs(simulation).items() if key[0] in known}
    deleted = before.keys() - now.keys()
    changed = {
        key: value
        for key, value in now.items()
        if key not in before or not np.array_equal(value, before[key])
    }
    if not deleted and not changed:
        yield baseline
        return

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
