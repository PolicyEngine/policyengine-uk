"""Entries in fractions of a penny that float32 storage drops.

The model holds amounts in float32. Pay entered as £40,200.001 is held as
£40,200, so nothing in the stored amount shows that it was entered a tenth of
a penny over a limit of £40,200. Each mark holds the signed difference
between the entry and the stored amount, and the Marriage Allowance rate test
(``policyengine_uk.utils.income_tax_allocation``) reads it. In a simulation
built from a dataset a mark only says that a fraction was lost: nearly every
projected amount loses one, and holding each difference takes gigabytes.

``Simulation._entered_fractions`` holds the marks, one array for each variable,
branch and period, and only where someone has one. A later input for the same
slot replaces its marks. The mapping is never changed in place, so a clone or
branch can share it.
"""

import numpy as np
from policyengine_core.simulations._builder_entities import _buffer_period, _input_key

from policyengine_uk.utils.supplied_inputs import _visible_branch_names

# Float64 holds a whole number of pence far more closely than this (in pounds).
WHOLE = 1e-6


def lost_fractions(value, signed=True):
    """Entry less float32 for sub-penny inputs, or None if none lost precision.

    Without ``signed``, only whether each entry lost a fraction.
    """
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
    if not lost.any():
        return None
    return np.where(lost, value - held, 0.0) if signed else lost


def mark_entry(simulation, variable, branch, period, lost):
    """Set the marks of one stored input, or clear them with None."""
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


def _stored_entries(values):
    """Match Core's buffer keys and its last non-null write for each row."""
    buffered = {
        _input_key(when): value for when, value in values.items() if value is not None
    }
    for key, value in buffered.items():
        if isinstance(value, float):
            yield _buffer_period(key), value


def _needs_penny(value):
    return (
        value >= 131_072
        and np.isfinite(value)
        and round(value, 2) != round(float(np.float32(value)), 2)
    )


def replace_childcare_pennies(simulation, variable, period, value):
    """Keep copies of stored pay, but take new pay from the original write."""
    pennies = simulation.__dict__.get("_childcare_pennies")
    is_pay = variable in ("employment_income", "employment_income_before_lsr")
    if pennies is None or (not is_pay and (variable, period) not in pennies):
        return
    updated = pennies.copy()
    if is_pay:
        previous = updated.pop(("employment_income", period), {})
        before = updated.pop(("employment_income_before_lsr", period), {})
        entries = {}
        if value is not None:
            pay = np.asarray(value, dtype=np.float64).reshape(-1)
            for row in np.flatnonzero(pay >= 131_072):
                amount = float(pay[row])
                old = previous.get(row, before.get(row))
                if old is not None and amount == float(np.float32(old)):
                    entries[row] = old
                elif _needs_penny(amount):
                    entries[row] = amount
        if entries:
            updated[variable, period] = entries
    else:
        updated.pop((variable, period), None)
    simulation._childcare_pennies = updated


def record_entered_fractions(simulation, situation, builder):
    """Mark the entries of a situation, which Core's builder puts straight
    into float32 arrays."""
    people = situation.get("people", {})
    person = simulation.populations["person"]
    if builder.has_axes or len(people) != person.count:
        return
    # Above £131,072 even whole pennies can coincide in float32.
    pennies = {}
    simulation._childcare_pennies = pennies
    marks = {}
    for row, inputs in enumerate(people.values()):
        for name, values in (inputs or {}).items():
            if not isinstance(values, dict):
                values = {builder.default_period: values}
            for when, value in _stored_entries(values):
                if _needs_penny(value):
                    key = (name, when)
                    pennies.setdefault(key, {})[row] = value
                lost = lost_fractions(value)
                if lost is not None:
                    key = (name, "default", when)
                    if key not in marks:
                        marks[key] = np.zeros(len(people))
                    marks[key][row] = lost
    for key, lost in marks.items():
        mark_entry(simulation, *key, lost)


def entry_correction(person, variable, period):
    """Signed amounts lost by the visible input, or None for an unmarked slot.

    In a simulation built from a dataset, whether each entry lost one.
    """
    simulation = person.simulation
    marks = simulation.__dict__.get("_entered_fractions")
    if marks:
        for branch in _visible_branch_names(simulation):
            if (variable, branch, period) in simulation._user_input_keys:
                lost = marks.get((variable, branch, period))
                if lost is not None and len(lost) == person.count:
                    return lost
                break
    return None


def entered_in_fractions(person, variable, period):
    """People whose input for ``variable`` lost a fraction of a penny."""
    lost = entry_correction(person, variable, period)
    return lost != 0 if lost is not None else np.zeros(person.count, dtype=bool)
