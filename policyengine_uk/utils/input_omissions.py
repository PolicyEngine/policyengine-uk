"""Track supplied rows through the periods stored by the core builder."""

import numpy as np
from policyengine_core.holders.helpers import PERIOD_HANDLERS
from policyengine_core.holders.holder import _selected_input_period
from policyengine_core.periods import key_period_size, period as period_
from policyengine_core.simulations._builder_mixed_inputs import (
    _positions_by_periods,
    _rows_by_period,
)


def _record_omissions(population, builder, name):
    """Missing rows by storage slot, shared by person and household readers."""
    stride = builder.entity_counts[population.entity.plural]
    noted = builder.input_rows.get(name, {})
    if not noted or all(len(rows) == stride for _, rows in noted.values()):
        return {}
    holder = population.get_holder(name)
    if holder.variable.is_neutralized:
        return {}
    periods = sorted(map(period_, noted), key=key_period_size)
    own = _rows_set_by_group(population, holder, builder, periods)
    if own is None:
        supplied = {key: rows for key, (_, rows) in noted.items()}
        own = {}
        for when, rows in _stored_rows(holder, periods, supplied).items():
            mask = np.zeros(stride, dtype=bool)
            mask[list(rows)] = True
            own[when] = np.tile(mask, population.count // stride)
    return {("default", when): ~mask for when, mask in own.items() if not mask.all()}


def _stored_rows(holder, periods, supplied):
    """The rows each stored period holds, where Core sets every row together.

    A direct entry replaces its own array, including any explicit zeros.
    """
    stores = {}
    for when in periods:
        rows = supplied[str(when)]
        if holder.variable.end is not None and when.start.date > holder.variable.end:
            continue
        unit = holder.variable.definition_period
        if when.unit == unit or holder.variable.set_input is None:
            stores[holder._storage_period(when)] = rows
            continue
        # set_input_dispatch_by_period fills only empty periods and
        # carries a previous array forward into later gaps.
        covered = _selected_input_period(holder.variable, when)
        start = covered.start
        end = start.offset(covered.size, covered.unit)
        while start < end:
            slot = holder._storage_period(start.period(unit))
            rows = stores.setdefault(slot, rows)
            start = start.offset(1, unit)
    return stores


def _rows_set_by_group(person, holder, builder, periods):
    """The rows that hold a value of their own in each stored period, where
    people gave the variable for different periods.

    From policyengine-core 3.49.44 (policyengine-core#875), Core sets each
    group of people who gave the same periods as if the group were alone, and
    takes only the group's rows from what that stored. Returns None where
    Core sets every row together instead: everyone gave the same periods, or
    only single periods, Core has no note of who gave each value, or the
    variable is neutralized.
    """
    variable = holder.variable
    if holder.simulation is None or variable.is_neutralized:
        return None
    if all(
        (when.unit, when.size) == (variable.definition_period, 1) for when in periods
    ):
        return None
    stride = builder.entity_counts.get(person.entity.plural, person.count)
    rows = _rows_by_period(builder, variable, stride)
    if not rows:
        return None
    own = {}
    for keys, positions in _positions_by_periods(rows, person.count, stride).items():
        given = [
            when
            for when in periods
            if str(when) in keys
            and (variable.end is None or when.start.date <= variable.end)
        ]
        # Only which years the group's inputs store matters here.
        no_rows = {str(when): set() for when in given}
        for when in _stored_rows(holder, given, no_rows):
            stored = own.setdefault(when, np.zeros(person.count, dtype=bool))
            stored[positions] = True
    # Core may carry a single month's value into slots filled by another
    # household's annual entry. Those are still omitted months. Let the
    # household's formula or normal carry-over decide their values.
    if variable.definition_period == "month":
        return own
    return _hold_earlier_rows(holder, periods, own)


def _hold_earlier_rows(holder, periods, own):
    """Add the rows whose earlier value Core keeps where a longer input that
    others gave fills their other months.

    Core's _hold_earlier_values does this where inputs carry over or are
    uprated. A row holds its own value there only if it held one in the
    earlier period.
    """
    variable = holder.variable
    if variable.set_input is not None and variable.set_input not in PERIOD_HANDLERS:
        return own
    carries = (
        holder.simulation.tax_benefit_system.auto_carry_over_input_variables
        and variable.calculate_output is None
    )
    if variable.uprating is None and not carries:
        return own
    settled = {}
    for given in periods:  # Shortest first, the order Core sets them in.
        if variable.end is not None and given.start.date > variable.end:
            continue
        spread = (
            variable.set_input is not None and given.unit != variable.definition_period
        )
        covered = _selected_input_period(variable, given) if spread else given
        inside = [
            when
            for when in {*own, *settled}
            if when == covered or (spread and covered.contains(when))
        ]
        source = None
        # Where two start together, the one that ends last carries over.
        for when in sorted(
            inside, key=lambda one: (one.start, one not in settled, one.size)
        ):
            if when in settled:
                source = when
                continue
            rows = own[when].copy()
            if source is not None:
                rows |= ~own[when] & settled[source]
            settled[when] = rows
    return {when: settled.get(when, rows) for when, rows in own.items()}
