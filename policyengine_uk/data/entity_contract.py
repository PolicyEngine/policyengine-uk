"""The identity contract a UK dataset meets before a simulation loads it.

A UK dataset names each person, benefit unit and household by an identifier,
and each person's benefit unit and household by a link: ``person_id``,
``person_benunit_id`` and ``person_household_id`` in the person table, and
``benunit_id`` and ``household_id`` in the group tables. The simulation stores
all five as 32-bit integers (``value_type = int``) and builds who lives with
whom from one year's tables (``Simulation.build_from_ids``).

So, in every year of a dataset:

- each identifier is a whole number, given as an integer or as a float with
  no fraction (``1`` and ``1.0`` are the same identifier; the text ``"1"`` is
  none), within the signed 64-bit integer range or held in an unsigned 64-bit
  integer column;
- each person, benefit unit and household has an identifier of its own;
- every link names a benefit unit or household of the same year;
- no two identifiers of one table become the same 32-bit integer.

A multi-year dataset holds the same people, benefit units and households in
every year, each person in the same benefit unit and household. A year's rows
may come in any order: ``align_years`` matches them to the first year's rows
by exact identifier, comparing signed and unsigned identifiers as the whole
numbers they are.

``check_entity_tables`` checks one year's identifier columns and
``align_years`` checks every year of a multi-year dataset. Each raises
``UKDatasetContractError`` for anything else. The message names the column,
the year and the first row at fault, and counts the rows or identifiers at
fault; it quotes no value from the data, so a refusal of licensed microdata
shows no record's values. An identifier outside the 32-bit range that becomes
no other identifier still loads, with the ``EntityIdWarning`` of
``policyengine_uk.utils.entity_ids``.
"""

import copy
from typing import Optional, Tuple

import numpy as np
import pandas as pd

# The identifier columns, in the order ``Simulation.build_from_ids`` takes
# them, and the table that holds each.
IDENTIFIER_COLUMNS = {
    "person_id": "person",
    "person_benunit_id": "person",
    "person_household_id": "person",
    "benunit_id": "benunit",
    "household_id": "household",
}
# Each table's own identifier column.
OWN_IDENTIFIERS = {
    "person": "person_id",
    "benunit": "benunit_id",
    "household": "household_id",
}
# The person column that links each person to a group of each kind.
LINKS = {"benunit": "person_benunit_id", "household": "person_household_id"}
NAMES = {"person": "person", "benunit": "benefit unit", "household": "household"}
PLURALS = {"person": "people", "benunit": "benefit units", "household": "households"}

INT64 = np.iinfo(np.int64)
INT32 = np.iinfo(np.int32)
# The smallest float that is too large for a 64-bit integer.
FLOAT_INT64_LIMIT = float(2**63)


class UKDatasetContractError(ValueError):
    """A UK dataset's identifiers break the identity contract."""


def _in_year(year) -> str:
    return "" if year is None else f" in {year}"


def _count(number: int, singular: str, plural: str) -> str:
    return f"{number} {singular if number == 1 else plural}"


# What a value that is no identifier is, named without quoting it.
OUTSIDE_INT64 = "a number outside the signed 64-bit integer range"


def value_kind(value) -> str:
    """What ``value``, which is no identifier, is, named without quoting it:
    "text", "a fraction" and so on."""
    if isinstance(value, (str, np.str_)):
        return "text"
    if isinstance(value, (bytes, np.bytes_)):
        return "bytes"
    if isinstance(value, (bool, np.bool_)):
        return "a boolean"
    if value is None or value is pd.NA or value is pd.NaT:
        return "a missing value"
    if isinstance(value, (float, np.floating)):
        if np.isnan(value):
            return "NaN"
        if not np.isfinite(value):
            return "an infinity"
        if value != np.trunc(value):
            return "a fraction"
        return OUTSIDE_INT64
    if isinstance(value, (int, np.integer)):
        return OUTSIDE_INT64
    return f"a value of type {type(value).__name__}"


def _refuse(column: str, year, row: int, kind: str):
    raise UKDatasetContractError(
        f"{column}{_in_year(year)} holds {kind} in row {row}, which is no "
        "identifier. Identifiers are whole numbers, such as 1 or 1.0, within "
        "the signed 64-bit integer range, or held in an unsigned 64-bit "
        "integer column."
    )


def _whole_number(column: str, year, row: int, value) -> int:
    """One identifier from an object column, as an integer."""
    if isinstance(value, (int, np.integer)) and not isinstance(value, (bool, np.bool_)):
        number = int(value)
    elif (
        isinstance(value, (float, np.floating))
        and np.isfinite(value)
        and value == np.trunc(value)
    ):
        number = int(value)
    else:
        _refuse(column, year, row, value_kind(value))
    if not INT64.min <= number <= INT64.max:
        _refuse(column, year, row, OUTSIDE_INT64)
    return number


def whole_identifiers(column: str, values, year=None) -> np.ndarray:
    """``values``, the identifiers of ``column``, as 64-bit integers: signed,
    or unsigned for an unsigned column holding a value beyond the signed
    range.

    Integer columns, float columns with no fractions and object columns of
    Python integers and floats (as a pandas column mixing them holds) give
    identifiers. Text, bytes, booleans, missing values, NaN, infinities,
    fractions and numbers outside the signed 64-bit integer range, other than
    in an unsigned integer column, do not. The simulation stores each
    identifier as its low 32 bits, as NumPy casts an integer to 32 bits.

    Raises:
        UKDatasetContractError: naming the column, the year, the first row
            at fault and what it holds, without quoting it.
    """
    array = np.asarray(values)
    if array.ndim != 1:
        raise UKDatasetContractError(
            f"{column}{_in_year(year)} must hold one identifier per row, not "
            f"an array of shape {array.shape}."
        )
    kind = array.dtype.kind
    if kind == "i":
        return array.astype(np.int64)
    if kind == "u":
        # Every unsigned integer is a whole number. Values beyond the signed
        # range keep their unsigned type: a signed cast would change them.
        if len(array) and array.max() > INT64.max:
            return array.astype(np.uint64)
        return array.astype(np.int64)
    if kind == "f":
        with np.errstate(invalid="ignore"):
            refused = np.flatnonzero(
                ~(np.isfinite(array) & (array == np.trunc(array)))
                | (array >= FLOAT_INT64_LIMIT)
                | (array < -FLOAT_INT64_LIMIT)
            )
        if len(refused):
            row = int(refused[0])
            _refuse(column, year, row, value_kind(array[row]))
        return array.astype(np.int64)
    if kind == "O":
        return np.array(
            [
                _whole_number(column, year, row, value)
                for row, value in enumerate(array)
            ],
            dtype=np.int64,
        )
    # Booleans, text, bytes, dates and other kinds hold no identifiers.
    if len(array):
        _refuse(column, year, 0, value_kind(array[0]))
    return np.zeros(0, dtype=np.int64)


def _comparable(*columns: np.ndarray) -> tuple:
    """``columns`` in a type that compares their values exactly: their own
    when they share it, and Python integers otherwise. NumPy compares a
    signed and an unsigned 64-bit integer as floats, which round."""
    if len({column.dtype for column in columns}) == 1:
        return columns
    return tuple(column.astype(object) for column in columns)


def identifier_positions(identifiers: np.ndarray, wanted: np.ndarray) -> np.ndarray:
    """The row of ``identifiers``, which are unique, holding each of
    ``wanted``, or -1 for one it does not hold, matched by exact value.

    Both are arrays from ``whole_identifiers``."""
    identifiers, wanted = _comparable(identifiers, wanted)
    return pd.Index(identifiers, dtype=identifiers.dtype).get_indexer(
        pd.Index(wanted, dtype=wanted.dtype)
    )


def _shared_rows(values: np.ndarray) -> np.ndarray:
    """The rows whose value another row also holds."""
    _, inverse, counts = np.unique(values, return_inverse=True, return_counts=True)
    return np.flatnonzero(counts[inverse.reshape(-1)] > 1)


def _first_pair(values: np.ndarray, rows: np.ndarray) -> tuple:
    """The first of ``rows`` and the next row holding the same value."""
    first = int(rows[0])
    second = int(np.flatnonzero(values == values[first])[1])
    return first, second


def _check_unique(column: str, ids: np.ndarray, year) -> None:
    rows = _shared_rows(ids)
    if len(rows):
        first, second = _first_pair(ids, rows)
        repeated = len(np.unique(ids[rows]))
        raise UKDatasetContractError(
            f"{column}{_in_year(year)} repeats "
            f"{_count(repeated, 'identifier', 'identifiers')}, the first in "
            f"rows {first} and {second}. Each person, benefit unit and "
            "household has an identifier of its own."
        )


def _check_int32(column: str, ids: np.ndarray, year) -> None:
    """Refuse distinct identifiers that become one when the simulation casts
    them to 32 bits, as it stores them (wrapping, as NumPy casts integers)."""
    stored = ids.astype(np.int32)
    rows = _shared_rows(stored)
    if len(rows):
        first, second = _first_pair(stored, rows)
        raise UKDatasetContractError(
            f"{column}{_in_year(year)} holds {len(rows)} identifiers that the "
            "simulation stores as the same 32-bit integer as another, the "
            f"first in rows {first} and {second}. Renumber the identifiers "
            f"within {INT32.min:,} to {INT32.max:,}."
        )


def check_entity_tables(
    person_id,
    person_benunit_id,
    person_household_id,
    benunit_id,
    household_id,
    *,
    year: Optional[int] = None,
) -> Tuple[np.ndarray, ...]:
    """Check one year's identifier columns, the arguments of
    ``Simulation.build_from_ids``.

    Args:
        person_id: Each person's identifier.
        person_benunit_id: Each person's benefit unit.
        person_household_id: Each person's household.
        benunit_id: Each benefit unit's identifier.
        household_id: Each household's identifier.
        year: The year the columns are for, which messages name.

    Returns:
        The five columns as ``whole_identifiers`` gives them, in the order
        given.

    Raises:
        UKDatasetContractError: If an identifier is not a whole number, a
            link column is not one value per person, an identifier repeats,
            two identifiers of one table become the same 32-bit integer, or
            a link names no benefit unit or household of the year.
    """
    ids = {
        column: whole_identifiers(column, values, year)
        for column, values in zip(
            IDENTIFIER_COLUMNS,
            (
                person_id,
                person_benunit_id,
                person_household_id,
                benunit_id,
                household_id,
            ),
        )
    }
    people = len(ids["person_id"])
    for link in LINKS.values():
        if len(ids[link]) != people:
            raise UKDatasetContractError(
                f"{link}{_in_year(year)} holds "
                f"{_count(len(ids[link]), 'value', 'values')} for "
                f"{_count(people, 'person', 'people')}. It names each person's "
                "group."
            )
    for column in OWN_IDENTIFIERS.values():
        _check_unique(column, ids[column], year)
        _check_int32(column, ids[column], year)
    for group, link in LINKS.items():
        own = OWN_IDENTIFIERS[group]
        missing = np.flatnonzero(identifier_positions(ids[own], ids[link]) < 0)
        if len(missing):
            raise UKDatasetContractError(
                f"{link}{_in_year(year)} puts "
                f"{_count(len(missing), 'person', 'people')} in a "
                f"{NAMES[group]} that {own} does not hold, the first in row "
                f"{int(missing[0])}. Each link names one of the year's "
                f"{PLURALS[group]}."
            )
    return tuple(ids[column] for column in IDENTIFIER_COLUMNS)


def _tables(single_year) -> dict:
    """The stored tables of a single-year dataset, by name."""
    return dict(zip(single_year.table_names, single_year.tables))


def _identifier_columns(tables: dict, year) -> tuple:
    columns = []
    for column, table in IDENTIFIER_COLUMNS.items():
        if column not in tables[table].columns:
            raise UKDatasetContractError(
                f"The {table} table{_in_year(year)} has no {column} column."
            )
        columns.append(tables[table][column])
    return tuple(columns)


def _first_row(rows: np.ndarray, year) -> str:
    """The first of ``rows``, rows of ``year``'s table, for a message, or
    nothing when there is none."""
    return f" (the first in row {int(rows[0])} of {year})" if len(rows) else ""


def _row_orders(ids: tuple, first_ids: tuple, year, first_year) -> dict:
    """For each table of ``year`` whose rows are not in ``first_year``'s
    order, the positions that put them in it. Refuses a year holding other
    people or groups than the first year, or other memberships."""
    named = dict(zip(IDENTIFIER_COLUMNS, ids))
    first_named = dict(zip(IDENTIFIER_COLUMNS, first_ids))
    orders = {}
    for table, column in OWN_IDENTIFIERS.items():
        current, first = named[column], first_named[column]
        positions = identifier_positions(current, first)
        missing = np.flatnonzero(positions < 0)
        # Both columns are unique, so with none missing the year holds an
        # added identifier exactly when it holds more rows. The added rows
        # are looked up only for the refusal.
        if len(missing) or len(current) != len(first):
            added = np.flatnonzero(identifier_positions(first, current) < 0)
            raise UKDatasetContractError(
                f"{column} in {year} holds other {PLURALS[table]} than in "
                f"{first_year}: {len(missing)} missing"
                f"{_first_row(missing, first_year)} and {len(added)} added"
                f"{_first_row(added, year)}. A multi-year dataset holds the "
                "same people, benefit units and households in every year."
            )
        if not np.array_equal(positions, np.arange(len(positions))):
            orders[table] = positions
    people = orders.get("person", slice(None))
    for group, link in LINKS.items():
        aligned, first_links = _comparable(named[link][people], first_named[link])
        moved = np.flatnonzero(aligned != first_links)
        if len(moved):
            raise UKDatasetContractError(
                f"{link} puts {_count(len(moved), 'person', 'people')} in "
                f"another {NAMES[group]} in {year} than in {first_year}, the "
                f"first in row {int(moved[0])} of {first_year}. Each person "
                "stays in the same benefit unit and household in every year."
            )
    return orders


def align_years(dataset, *, in_place: bool = False):
    """Check every year of a multi-year dataset, and put each year's rows in
    its first year's order.

    The first year is the earliest. Each year must pass
    ``check_entity_tables`` and hold the same people, benefit units and
    households as the first year, each person in the same benefit unit and
    household. Rows may come in any order: each table is reordered by exact
    identifier to the first year's row order and takes the first year's
    index labels, so a row position and an index label name the same record
    in every year. Each table keeps its own index level names when its index
    has as many levels as the first year's; otherwise its levels are
    unnamed.

    No table is edited. ``dataset`` itself is returned when every year is
    already in order. Otherwise, with ``in_place``, the years of ``dataset``
    take the reordered tables; without it, ``dataset`` is unchanged and a new
    dataset, sharing every table that keeps its order, is returned.

    Args:
        dataset: A ``UKMultiYearDataset``.
        in_place: Whether to give ``dataset``'s own years the reordered
            tables.

    Returns:
        The dataset with every year's rows in the first year's order.

    Raises:
        UKDatasetContractError: If a year breaks ``check_entity_tables``, or
            holds other people, benefit units, households or memberships
            than the first year.
    """
    years = sorted(dataset.years)
    if not years:
        return dataset
    first_year = years[0]
    first_tables = _tables(dataset[first_year])
    first_ids = check_entity_tables(
        *_identifier_columns(first_tables, first_year), year=first_year
    )
    changes = {}
    for year in years[1:]:
        tables = _tables(dataset[year])
        columns = _identifier_columns(tables, year)
        ids = tuple(
            whole_identifiers(column, values, year)
            for column, values in zip(IDENTIFIER_COLUMNS, columns)
        )
        if all(
            np.array_equal(*_comparable(each, first))
            for each, first in zip(ids, first_ids)
        ):
            # The first year's identifiers, in its order, pass as they do.
            orders = {}
        else:
            ids = check_entity_tables(*columns, year=year)
            orders = _row_orders(ids, first_ids, year, first_year)
        changed = {}
        for name, table in tables.items():
            # The first year's labels under this table's own level names: a
            # name can be a column too, which pandas then reads ambiguously.
            # An index with another number of levels has a name count that
            # does not match the first year's levels, which pandas refuses,
            # so its levels are left unnamed. The first year's names are not
            # copied either, since one of them can be a column of this table.
            first_index = first_tables[name].index
            if table.index.nlevels == first_index.nlevels:
                names = table.index.names
            else:
                names = [None] * first_index.nlevels
            index = first_index.set_names(names)
            if name in orders:
                changed[name] = table.iloc[orders[name]].set_axis(index, axis=0)
            elif table.index.nlevels != index.nlevels or not table.index.equals(index):
                # pandas can call a one-level index of tuples equal to a
                # multi-level index of the same tuples, so depth is checked
                # first.
                changed[name] = table.set_axis(index, axis=0)
        if changed:
            changes[year] = changed
    if not changes:
        return dataset
    if not in_place:
        dataset = copy.copy(dataset)
        dataset.datasets = dict(dataset.datasets)
    for year, changed in changes.items():
        single_year = dataset.datasets[year]
        if not in_place:
            single_year = copy.copy(single_year)
            dataset.datasets[year] = single_year
        for name, table in changed.items():
            setattr(single_year, name, table)
    return dataset
