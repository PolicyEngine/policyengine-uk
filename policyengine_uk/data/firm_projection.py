"""Opt-in projection of a dataset's firm table to later years.

A firm table is projected only when its dataset declares it may be: the
``firm_projection`` declaration names the year the firm table's values are
at (``data_year``) and the version of the class map
(``firm_uprating_indices.yaml``) the dataset was built for; a projected year
also records the original data year (``source_data_year``). The data year
must not be before the dataset's own year. Without a declaration, every
later year uses the data-year table unchanged.

In a projected year each firm input in a class of the map is its anchor value
times index(year) / index(anchor year), in one multiplication, where the index
is the cumulative level of the class's growth series. A keyed column
``<variable>__<YYYY>`` is the variable's value from YYYY onwards: it is grown
from its own anchor, YYYY or the data year if later, and never before it. The
loader (``firm_table_for_year``) then takes the latest key at or before the
year, so the value it loads is the keyed value times index(year) /
index(YYYY). Inputs in the map's flat and never lists, and their keyed
columns, stay as given. A stored column of a firm variable with a formula is
dropped, so the formula runs.

H5 files store the declaration as UTF-8 JSON in the root attribute
``policyengine_uk.firm_projection`` (a multi-year file, on each
``/time_period/<year>`` group).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path

import h5py
import numpy as np
import pandas as pd
import yaml

FIRM_PROJECTION_ATTRIBUTE = "policyengine_uk.firm_projection"
FIRM_UPRATING_MAP_PATH = Path(__file__).parent / "firm_uprating_indices.yaml"
_GROWTH_SERIES = "gov.economic_assumptions.yoy_growth."
_INDEX_LEVELS = "gov.economic_assumptions.indices."


_REQUIRED_FIELDS = {"data_year", "map_version"}
_OPTIONAL_FIELDS = {"source_data_year"}


def _check_year(name: str, value: object) -> None:
    if type(value) is not int or not 1 <= value <= 9999:
        raise ValueError(
            f"firm_projection {name} must be an integer year from 1 to 9999"
        )


@dataclass(frozen=True)
class FirmProjection:
    """A dataset's declaration that its firm table may be projected.

    ``data_year`` is the year the firm table's values are at. A projected
    year records its own year there, and the data year it was projected from
    in ``source_data_year``, which is None in a table as built.
    """

    data_year: int
    map_version: int
    source_data_year: int | None = None

    def __post_init__(self) -> None:
        _check_year("data_year", self.data_year)
        if type(self.map_version) is not int or self.map_version < 1:
            raise ValueError("firm_projection map_version must be a positive integer")
        if self.source_data_year is not None:
            _check_year("source_data_year", self.source_data_year)
            if self.source_data_year > self.data_year:
                raise ValueError(
                    "firm_projection source_data_year must be at or before data_year"
                )

    def as_dict(self) -> dict[str, int]:
        declaration = {"data_year": self.data_year, "map_version": self.map_version}
        if self.source_data_year is not None:
            declaration["source_data_year"] = self.source_data_year
        return declaration


def parse_firm_projection(value: object) -> FirmProjection | None:
    """Validate an explicit declaration; None declares nothing."""
    if value is None or isinstance(value, FirmProjection):
        return value
    if not isinstance(value, Mapping) or not (
        _REQUIRED_FIELDS <= set(value) <= _REQUIRED_FIELDS | _OPTIONAL_FIELDS
    ):
        raise ValueError(
            "firm_projection must contain data_year and map_version, and "
            "optionally source_data_year"
        )
    return FirmProjection(
        value["data_year"], value["map_version"], value.get("source_data_year")
    )


def merge_firm_projection(declared: object, stored: object) -> FirmProjection | None:
    """Accept matching caller and file declarations and refuse a conflict."""
    declared = parse_firm_projection(declared)
    stored = parse_firm_projection(stored)
    if declared is not None and stored is not None and declared != stored:
        raise ValueError("Conflicting firm_projection declarations")
    return declared if declared is not None else stored


def read_firm_projection(
    file_path: str | Path | None, group: str = "/"
) -> FirmProjection | None:
    """Read a declaration without changing the H5 file."""
    if file_path is None:
        return None
    with h5py.File(file_path, "r") as file:
        if group not in file:
            return None
        value = file[group].attrs.get(FIRM_PROJECTION_ATTRIBUTE)
    if value is None:
        return None
    try:
        if isinstance(value, bytes):
            value = value.decode("utf-8")
        if not isinstance(value, str):
            raise ValueError("expected a JSON object")
        value = json.loads(value)
    except (UnicodeError, TypeError, ValueError) as error:
        raise ValueError("Invalid firm_projection JSON declaration") from error
    return parse_firm_projection(value)


def write_firm_projection(
    file_path: str | Path, value: object, group: str = "/"
) -> None:
    """Write only the declaration, removing a stale one; other attributes stay."""
    declaration = parse_firm_projection(value)
    with h5py.File(file_path, "r+") as file:
        attributes = file[group].attrs
        if declaration is None:
            if FIRM_PROJECTION_ATTRIBUTE in attributes:
                del attributes[FIRM_PROJECTION_ATTRIBUTE]
        else:
            attributes[FIRM_PROJECTION_ATTRIBUTE] = json.dumps(
                declaration.as_dict(), sort_keys=True
            )


@lru_cache(maxsize=1)
def _firm_uprating_map() -> dict:
    with open(FIRM_UPRATING_MAP_PATH, "r") as file:
        return yaml.safe_load(file)


def firm_uprating_map_version() -> int:
    """The version of the class map this policyengine-uk projects with."""
    return _firm_uprating_map()["version"]


def firm_uprating_classes() -> dict[str, dict]:
    """Each class of the map: its growth series and its variables."""
    return {
        name: {"index": spec["index"], "variables": tuple(spec["variables"])}
        for name, spec in _firm_uprating_map()["classes"].items()
    }


def firm_flat_inputs() -> tuple[str, ...]:
    return tuple(_firm_uprating_map()["flat"])


def firm_never_uprated_inputs() -> tuple[str, ...]:
    return tuple(_firm_uprating_map()["never"])


def index_level_path(growth_series: str) -> str:
    """The cumulative index of a growth series, which the projection reads."""
    if not growth_series.startswith(_GROWTH_SERIES):
        raise ValueError(
            f"A firm uprating class's index must be a growth series under "
            f"{_GROWTH_SERIES[:-1]}, not {growth_series!r}"
        )
    return _INDEX_LEVELS + growth_series[len(_GROWTH_SERIES) :]


def firm_index_by_variable() -> dict[str, str]:
    """The growth series of each firm input the projection grows."""
    return {
        variable: spec["index"]
        for spec in firm_uprating_classes().values()
        for variable in spec["variables"]
    }


def firm_uprating_input_paths() -> set[str]:
    """Every parameter the firm projection reads: each class's growth series
    and its cumulative index."""
    series = {spec["index"] for spec in firm_uprating_classes().values()}
    return series | {index_level_path(path) for path in series}


def _index_ratio(parameters, growth_series: str, anchor: int, year: int) -> float:
    from policyengine_core.simulations.simulation import _uprating_index_value

    path = index_level_path(growth_series)
    index = parameters.get_child(path)
    levels = [
        _uprating_index_value(index, f"{when:04d}-01-01") for when in (anchor, year)
    ]
    if levels[0] is None or levels[1] is None or not levels[0] > 0:
        raise ValueError(
            f"The firm projection cannot grow from {anchor} to {year} by "
            f"{path!r}: its levels there are {levels}."
        )
    # A Python float keeps a float32 column float32.
    return float(levels[1] / levels[0])


def _base_rows(current: pd.DataFrame, base: pd.DataFrame) -> pd.DataFrame:
    """``base``'s rows in ``current``'s order, matched by firm_id where both
    tables give it, else by position."""
    if "firm_id" in current.columns and "firm_id" in base.columns:
        current_ids = current["firm_id"].to_numpy()
        base_ids = base["firm_id"].to_numpy()
        if np.array_equal(current_ids, base_ids):
            return base
        if pd.Index(base_ids).is_unique:
            positions = pd.Index(base_ids).get_indexer(current_ids)
            if (positions >= 0).all():
                return base.iloc[positions]
    elif len(current) == len(base):
        return base
    raise ValueError(
        "The firm table of a projected year must hold the data year's firms: "
        "its firm_id values are not all in the data year's table."
    )


def _projected_columns(table: pd.DataFrame):
    """Each column of ``table`` with the variable it gives and its key year
    (None for the variable's own column)."""
    from policyengine_uk.data.dataset_schema import year_keyed_column

    for column in table.columns:
        keyed = year_keyed_column(column)
        name, key_year = (column, None) if keyed is None else keyed
        yield column, name, key_year


def _is_formula_output(name: str, system) -> bool:
    from policyengine_uk.data.dataset_schema import has_formula

    return name in system.variables and (
        system.variables[name].entity.key == "firm"
        and has_formula(system.variables[name])
    )


def uprate_firm_table(current, base, parameters, tax_benefit_system=None):
    """Project ``base``'s firm table to ``current``'s year, in ``current``.

    ``base`` is the dataset's first year, whose ``firm_projection``
    declaration governs; ``current`` is a later year. Without a declaration,
    or without firm tables, ``current`` is returned unchanged. Each column of
    a class in the map, base or keyed, becomes the base table's value times
    index(year) / index(anchor), where its anchor is the data year, or a
    keyed column's year if later; a column whose anchor is not before the
    year takes the base value as it is. Stored columns of firm variables
    with a formula are dropped, or, where the variable has keyed columns,
    left missing so that the formula runs until a key applies. Flat and
    never inputs keep ``current``'s values. ``current``'s declaration then
    records the year its values are at, so a saved year file is not grown
    twice when it is projected again, and the original data year as
    ``source_data_year``. A declared data year before ``base``'s own year is
    refused: the table would hold that year's values in ``base``'s year.
    """
    declaration = parse_firm_projection(getattr(base, "_firm_projection", None))
    if declaration is None or base._firm is None or current._firm is None:
        return current
    version = firm_uprating_map_version()
    if declaration.map_version != version:
        raise ValueError(
            f"The dataset declares firm uprating map version "
            f"{declaration.map_version}, but this policyengine-uk projects firm "
            f"tables with version {version}. Rebuild the dataset for this map."
        )
    base_year = int(base.time_period)
    if declaration.data_year < base_year:
        raise ValueError(
            f"The dataset declares firm data year {declaration.data_year}, "
            f"before its own year {base.time_period}: its firm table would hold "
            f"{declaration.data_year} values in {base.time_period}. Give the firm "
            "table at the dataset's year, or remove the declaration to carry it "
            "unchanged."
        )
    if tax_benefit_system is None:
        from policyengine_uk.system import system as tax_benefit_system

    year = int(current.time_period)
    indices = firm_index_by_variable()
    base_table = _base_rows(current._firm, base._firm)
    table = current._firm.copy()
    keyed = {name for _, name, key_year in _projected_columns(table) if key_year}
    ratios = {}
    drop = []
    for column, name, key_year in _projected_columns(table):
        if _is_formula_output(name, tax_benefit_system):
            if key_year is not None:
                continue
            if name in keyed:
                # The keyed columns need their base column: leave it missing.
                table[column] = np.full(len(table), np.nan)
            else:
                drop.append(column)
            continue
        if name not in indices or column not in base_table.columns:
            continue
        anchor = declaration.data_year if key_year is None else key_year
        anchor = max(anchor, declaration.data_year)
        values = base_table[column].to_numpy()
        if year > anchor:
            key = (indices[name], anchor)
            if key not in ratios:
                ratios[key] = _index_ratio(parameters, indices[name], anchor, year)
            values = values * ratios[key]
        table[column] = values
    current.firm = table.drop(columns=drop)
    if year > declaration.data_year:
        current.firm_projection = FirmProjection(
            year,
            declaration.map_version,
            declaration.source_data_year or declaration.data_year,
        )
    else:
        current.firm_projection = declaration
    return current


def reset_firm_projection(current, base, tax_benefit_system=None):
    """Return ``current``'s projected firm columns to ``base``'s values.

    Only a declared ``base`` was projected, so an undeclared one leaves
    ``current`` as it is. The columns of the map's classes, base and keyed,
    and the stored formula outputs the projection dropped or left missing,
    take the base table's values, and ``current`` takes the base declaration.
    """
    if (
        getattr(base, "_firm_projection", None) is None
        or base._firm is None
        or current._firm is None
    ):
        return current
    if tax_benefit_system is None:
        from policyengine_uk.system import system as tax_benefit_system

    indices = firm_index_by_variable()
    base_table = _base_rows(current._firm, base._firm)
    table = current._firm.copy()
    for column, name, _ in _projected_columns(base_table):
        formula_output = _is_formula_output(name, tax_benefit_system)
        if (name in indices and column in table.columns) or formula_output:
            table[column] = base_table[column].to_numpy()
    current.firm = table
    current.firm_projection = base.firm_projection
    return current
