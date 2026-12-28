"""Entries in fractions of a penny that float32 storage drops.

The model holds amounts in float32. Pay entered as £40,200.001 is held as
£40,200, so nothing in the stored amount shows that it was entered a tenth of
a penny over a limit of £40,200. The simulation keeps a mark for each person
whose entry lost a fraction that way, and the Marriage Allowance rate test
(``policyengine_uk.utils.income_tax_allocation``) reads it.

``Simulation._entered_fractions`` holds the marks, one array for each variable,
branch and period, and only where someone has one. A later input for the same
slot replaces its marks. The mapping is never changed in place, so a clone or
branch can share it.
"""

import numpy as np
from policyengine_core.periods import period

from policyengine_uk.utils.supplied_inputs import _visible_branch_names

# Float64 holds a whole number of pence far more closely than this (in pounds).
WHOLE = 1e-6


def lost_fractions(value):
    """Which amounts in ``value`` are not in whole pence and lose their
    fraction in float32, or None where none does. An amount float32 holds
    exactly loses nothing, and its distance from whole pence still shows."""
    try:
        value = np.asarray(value)
        if value.dtype.kind != "f" or value.dtype.itemsize <= 4:
            return None
        value = value.astype(np.float64)
        with np.errstate(over="ignore", invalid="ignore"):
            held = value.astype(np.float32).astype(np.float64)
            lost = (np.abs(value - np.round(value, 2)) > WHOLE) & (held != value)
    except (TypeError, ValueError):
        return None
    return lost if lost.any() else None


def mark_entry(simulation, variable, branch, period, lost):
    """Set the marks of one stored input, or clear them with None."""
    if variable.startswith(
        ("statutory_maternity_pay_", "statutory_paternity_pay_")
    ) and variable.endswith("_weeks"):
        holder = simulation.get_holder(variable)
        omissions = getattr(holder, "_split_omissions", {})
        if (branch, period) in omissions:
            holder._split_omissions = omissions.copy()
            del holder._split_omissions[branch, period]
    marks = simulation.__dict__.get("_entered_fractions") or {}
    key = (variable, branch, period)
    if lost is None and key not in marks:
        return
    marks = {k: v for k, v in marks.items() if k != key}
    if lost is not None:
        marks[key] = lost
    simulation._entered_fractions = marks


def move_marks(simulation, before, donor, target):
    """Follow ``Simulation.move_values``, which stores ``donor``'s float32
    amounts as inputs for ``target``. ``before`` holds the marks from before
    the move."""
    for (name, _, period), lost in (before or {}).items():
        if name == donor:
            mark_entry(simulation, donor, "default", period, None)
            mark_entry(simulation, target, simulation.branch_name, period, lost)


def record_entered_fractions(simulation, situation, builder):
    """Mark the entries of a situation, which Core's builder puts straight
    into float32 arrays."""
    people = situation.get("people", {})
    person = simulation.populations["person"]
    if builder.has_axes or len(people) != person.count:
        return
    # Core fills missing boolean entries with False. Childcare needs to
    # distinguish those rows from an explicitly identified non-partner.
    roles = {}
    simulation._entered_childcare_roles = roles
    # Above £131,072 even whole pennies can coincide in float32.
    pennies = {}
    simulation._childcare_pennies = pennies
    marks = {}
    for row, inputs in enumerate(people.values()):
        for name, values in (inputs or {}).items():
            if not isinstance(values, dict):
                values = {builder.default_period: values}
            for when, value in values.items():
                if name == "is_claimant_or_partner" and value is not None:
                    when_entered = period(str(when))
                    if when_entered not in roles:
                        roles[when_entered] = np.zeros(len(people), dtype=bool)
                    roles[when_entered][row] = True
                if (
                    isinstance(value, float)
                    and value >= 131_072
                    and np.isfinite(value)
                    and round(value, 2) != round(float(np.float32(value)), 2)
                ):
                    key = (name, period(str(when)))
                    pennies.setdefault(key, {})[row] = value
                if isinstance(value, float) and lost_fractions(value) is not None:
                    key = (name, "default", period(str(when)))
                    marks.setdefault(key, np.zeros(len(people), dtype=bool))[row] = True
    for key, lost in marks.items():
        mark_entry(simulation, *key, lost)


def entered_in_fractions(person, variable, period):
    """People whose input for ``variable`` lost a fraction of a penny."""
    simulation = person.simulation
    marks = simulation.__dict__.get("_entered_fractions")
    if marks:
        for branch in _visible_branch_names(simulation):
            if (variable, branch, period) in simulation._user_input_keys:
                lost = marks.get((variable, branch, period))
                if lost is not None and len(lost) == person.count:
                    return lost
                break
    return np.zeros(person.count, dtype=bool)
