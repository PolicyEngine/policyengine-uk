"""Check enum inputs while their original positions and row IDs are available."""

from numbers import Number

import numpy as np
from policyengine_core.enums import Enum


def check_positions(variable, values, ids=()):
    """Leave names to Core. Never cast a position to the storage dtype here."""
    if values is None or isinstance(values, (str, bytes, Enum)):
        return
    size = len(variable.possible_values)

    def reject(row, value):
        who = ids[row] if row < len(ids) else row
        raise ValueError(
            f"{variable.name}: invalid position {value} for {variable.entity.key} "
            f"{who}. Expected a whole number from 0 to {size - 1}."
        )

    # Keep mixed lists as objects: inferring a common dtype can turn numbers
    # into strings, or round a large integer before we can report it.
    if isinstance(values, Number):
        items = (values,)
    else:
        dtype = object if isinstance(values, (list, tuple)) else None
        array = np.asarray(values, dtype=dtype).ravel()
        if not array.size or array.dtype.kind in "USb":
            return
        # On a valid integer column only two reductions are needed. Build
        # a mask to locate the first bad row only if a bound failed.
        if array.dtype.kind in "iu" and array.min() >= 0 and array.max() < size:
            return
        if array.dtype.kind in "iuf":
            valid = (array >= 0) & (array < size)
            if array.dtype.kind == "f":
                valid &= array == np.floor(array)
            if not valid.all():
                row = valid.argmin()
                reject(row, array[row])
            return
        items = array
    for row, value in enumerate(items):
        if not isinstance(value, Number):
            continue
        if isinstance(value, (complex, np.complexfloating)):
            reject(row, value)
        try:
            position = int(value)
        except (OverflowError, TypeError, ValueError):
            reject(row, value)
        if value != position or not 0 <= position < size:
            reject(row, value)


def check_situation_positions(system, situation):
    """Core prepares both flat and per-entity inputs before calling set_input."""

    def check_fields(fields, ids):
        for name, entries in fields.items():
            variable = system.variables.get(name)
            if variable is not None and variable.value_type is Enum:
                values = entries.values() if isinstance(entries, dict) else (entries,)
                for value in values:
                    check_positions(variable, value, ids)

    entities = system.entities_plural()
    if not any(key in entities for key in situation):
        check_fields(situation, ())
        return
    for key, rows in situation.items():
        if key in entities and isinstance(rows, dict):
            for identifier, fields in rows.items():
                if isinstance(fields, dict):
                    check_fields(fields, (identifier,))

    # Even integral endpoints can give fractional positions between them.
    for group in situation.get("axes") or ():
        for axis in group:
            variable = system.variables.get(axis.get("name"))
            if variable is None or variable.value_type is not Enum:
                continue
            rows = list(situation.get(variable.entity.plural, {}))
            index = axis.get("index", 0)
            who = rows[index] if 0 <= index < len(rows) else index
            start = axis["min"]
            stop = axis.get("max", start)
            check_positions(variable, start, (who,))
            check_positions(variable, stop, (who,))
            count = group[0]["count"]
            if count > 2:
                check_positions(variable, start + (stop - start) / (count - 1), (who,))
