"""Who a situation left out of an input it gives to somebody else.

Core stores one array for each input and year, so once a situation gives one
person pay for 2022, everybody without an entry holds the default for 2022,
as if they had been entered at £0 (#3350). ``Simulation._entry_gaps`` keeps
the rows left out, one array for each variable, branch and period, and only
where a situation leaves somebody out. A later input for the same slot covers
every row and removes its record. The mapping is never changed in place, so a
clone or branch can share it, as with ``policyengine_uk.utils.entered_fractions``.
"""

import numpy as np
from policyengine_core.periods import period as period_

from policyengine_uk.utils.supplied_inputs import _visible_branch_names


def record_entry_gaps(simulation, situation, builder):
    """Record the rows a situation leaves out of each input it gives.

    With axes, or with a group the situation doesn't list, the rows don't
    follow the situation's order. Nothing is recorded then, and every row
    counts as entered.
    """
    if builder.has_axes:
        return
    gaps = {}
    for population in simulation.populations.values():
        members = situation.get(population.entity.plural)
        if not isinstance(members, dict) or len(members) != population.count:
            continue
        for row, inputs in enumerate(members.values()):
            for name, values in (inputs or {}).items():
                if name not in simulation.tax_benefit_system.variables:
                    continue
                if not isinstance(values, dict):
                    values = {builder.default_period: values}
                for when, value in values.items():
                    if value is None:
                        continue
                    key = (name, "default", str(period_(str(when))))
                    left_out = gaps.setdefault(key, np.ones(population.count, bool))
                    left_out[row] = False
    simulation._entry_gaps = {key: rows for key, rows in gaps.items() if rows.any()}


def forget_entry_gap(simulation, variable, branch, period):
    """Drop the record of a slot that an input now covers."""
    gaps = simulation.__dict__.get("_entry_gaps")
    key = (variable, branch, str(period))
    if gaps and key in gaps:
        simulation._entry_gaps = {k: rows for k, rows in gaps.items() if k != key}


def move_entry_gaps(simulation, before, donor, target):
    """Follow ``Simulation.move_values``, which stores ``donor``'s amounts as
    inputs for ``target``. ``before`` holds the records from before the move."""
    moved = {
        (target, simulation.branch_name, when): rows
        for (name, _, when), rows in (before or {}).items()
        if name == donor
    }
    if moved:
        kept = simulation.__dict__.get("_entry_gaps") or {}
        simulation._entry_gaps = {
            **{key: rows for key, rows in kept.items() if key[0] != donor},
            **moved,
        }


def entered_rows(population, variable, period):
    """The rows of ``population`` entered for an input the simulation holds."""
    simulation = population.simulation
    gaps = simulation.__dict__.get("_entry_gaps")
    if gaps:
        for branch in _visible_branch_names(simulation):
            if (variable, branch, period) in simulation._user_input_keys:
                left_out = gaps.get((variable, branch, str(period)))
                if left_out is not None and len(left_out) == population.count:
                    return ~left_out
                break
    return np.ones(population.count, dtype=bool)
