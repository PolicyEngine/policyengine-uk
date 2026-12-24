"""Read and check the rows of a fee table.

A fee table is a folder of parameter YAML files, one per body that charges
(``<body>.yaml``). Each top-level key of a body file other than
``description``, ``metadata`` and ``documentation`` is a row, at the
parameter path ``<prefix>.<body>.<fee>``. A row's structure sits in its
``metadata.fee`` mapping; its numbers are ordinary child parameters, so a
reform changes them like any other parameter.

Variables are loaded before parameters are processed, so the structure is
read from the files on disk here, not from the parameter tree.
"""

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import List, Optional, Tuple

import yaml

# The C loader parses the table's files about three times as fast as the
# pure-Python loader that yaml.safe_load uses. policyengine-core registers a
# date constructor on CSafeLoader that returns strings, so this subclass puts
# back PyYAML's own, and the parsed values of every current file are those of
# yaml.safe_load. It keeps core's check that raises on a repeated key, which
# yaml.safe_load did not make. Without libyaml it falls back to the
# pure-Python loader.
try:

    class TableLoader(yaml.CSafeLoader):
        pass

except AttributeError:

    class TableLoader(yaml.SafeLoader):
        pass


TableLoader.add_constructor(
    "tag:yaml.org,2002:timestamp",
    yaml.constructor.SafeConstructor.construct_yaml_timestamp,
)

SHAPES = ("flat", "banded", "rate", "share", "variable")
NODE_KEYS = ("description", "metadata", "documentation")
# The child parameters each shape needs, besides in_force.
SHAPE_CHILDREN = {
    "flat": ("amount",),
    "banded": ("amount", "tier"),
    "rate": ("rate",),
    "share": ("total", "sector_base"),
    "variable": (),
}


class FeeTableError(ValueError):
    """A row of the fee table is not well formed."""


@dataclass(frozen=True)
class UnitsInput:
    """The generated input that holds a row's count or base."""

    label: str
    unit: str
    # Where set, the input has a formula giving 1 where every condition
    # holds and 0 elsewhere, which a supplied value overrides.
    default_where: Tuple[Tuple[str, object], ...] = ()


@dataclass(frozen=True)
class Tiers:
    measures: Tuple[Tuple[str, str], ...]
    combine: str
    upper_inclusive: bool


@dataclass(frozen=True)
class Row:
    body: str
    fee: str
    path: str
    shape: str
    total: str
    payee: str
    nations: Tuple[str, ...]
    label: str
    description: str
    conditions: Tuple[Tuple[str, object], ...] = ()
    units_variable: Optional[str] = None
    units_input: Optional[UnitsInput] = None
    tiers: Optional[Tiers] = None
    variable: Optional[str] = None
    tier_count: int = 0
    references: Tuple[Tuple[str, str], ...] = field(default=())

    @property
    def key(self) -> str:
        return f"{self.body}__{self.fee}"


def _fail(where: str, message: str) -> None:
    raise FeeTableError(f"{where}: {message}")


def _pairs(mapping, where: str, name: str) -> Tuple[Tuple[str, object], ...]:
    if mapping is None:
        return ()
    if not isinstance(mapping, dict):
        _fail(where, f"{name} must be a mapping")
    return tuple(
        (str(k), tuple(v) if isinstance(v, list) else v) for k, v in mapping.items()
    )


def _references(node: dict) -> List[Tuple[str, str]]:
    found = []
    if not isinstance(node, dict):
        return found
    metadata = node.get("metadata") or {}
    for reference in metadata.get("reference") or []:
        if isinstance(reference, dict) and reference.get("href"):
            found.append((str(reference.get("title", "")), reference["href"]))
    for key, child in node.items():
        if key not in NODE_KEYS and isinstance(child, dict):
            found.extend(_references(child))
    return found


def _first_in_force_is_false(in_force: dict, where: str) -> None:
    values = in_force.get("values") if isinstance(in_force, dict) else None
    if not isinstance(values, dict) or not values:
        _fail(where, "in_force must have dated values")
    first_date = min(str(date) for date in values)
    first = next(v for d, v in values.items() if str(d) == first_date)
    if isinstance(first, dict):
        first = first.get("value")
    if first is not False:
        _fail(
            where,
            "the first in_force value must be false, so the years before the "
            "first verified amount give 0 rather than a backdated amount",
        )
    _in_force_ends_cite_the_law(values, where)


def _in_force_ends_cite_the_law(values: dict, where: str) -> None:
    """A charge stops only where the law ends it, so a false that follows a
    true must cite the end date, repeal, closure or zero rate it rests on.
    Without one, the last amounts carry forward."""
    seen_true = False
    for date in sorted(values, key=str):
        entry = values[date]
        value = entry.get("value") if isinstance(entry, dict) else entry
        if value is True:
            seen_true = True
        elif value is False and seen_true:
            metadata = entry.get("metadata") if isinstance(entry, dict) else None
            reference = (metadata or {}).get("reference")
            if not reference:
                _fail(
                    where,
                    f"in_force turns false on {date} without a reference: cite "
                    "the end date, repeal, closure or zero rate that ends the "
                    "charge, or leave the last amounts to carry forward",
                )


def parse_row(body: str, fee: str, node: dict, prefix: str) -> Row:
    where = f"{prefix}.{body}.{fee}"
    if not isinstance(node, dict):
        _fail(where, "a row must be a mapping")
    metadata = node.get("metadata") or {}
    spec = metadata.get("fee")
    if not isinstance(spec, dict):
        _fail(where, "metadata.fee is missing")
    shape = spec.get("shape")
    if shape not in SHAPES:
        _fail(where, f"shape must be one of {', '.join(SHAPES)}, not {shape!r}")
    total = spec.get("total")
    if not isinstance(total, str) or not total:
        _fail(where, "total must name exactly one total")
    for name in ("payee", "nations"):
        if spec.get(name) in (None, "", []):
            _fail(where, f"{name} is missing")
    nations = spec["nations"]
    nations = (nations,) if isinstance(nations, str) else tuple(nations)
    if "in_force" not in node:
        _fail(where, "in_force is missing")
    _first_in_force_is_false(node["in_force"], where)
    for child in SHAPE_CHILDREN[shape]:
        if child not in node:
            _fail(where, f"a {shape} row needs the {child} parameter")

    units_variable = None
    units_input = None
    variable = None
    tiers = None
    tier_count = 0
    if shape == "variable":
        variable = spec.get("variable")
        if not isinstance(variable, str) or not variable:
            _fail(where, "a variable row must name its variable")
    else:
        units = spec.get("units")
        if isinstance(units, str):
            units_variable = units
        elif isinstance(units, dict) and isinstance(units.get("input"), dict):
            spec_input = units["input"]
            if not spec_input.get("label") or not spec_input.get("unit"):
                _fail(where, "units.input needs a label and a unit")
            units_input = UnitsInput(
                label=str(spec_input["label"]),
                unit=str(spec_input["unit"]),
                default_where=_pairs(
                    units.get("default_where"), where, "units.default_where"
                ),
            )
        else:
            _fail(where, "units must name a variable or describe an input")
    if shape == "banded":
        spec_tiers = spec.get("tiers") or {}
        measures = _pairs(spec_tiers.get("measures"), where, "tiers.measures")
        if not measures:
            _fail(where, "a banded row needs at least one tier measure")
        combine = spec_tiers.get("combine", "lowest")
        if combine not in ("lowest", "highest"):
            _fail(where, "tiers.combine must be lowest or highest")
        tiers = Tiers(
            measures=measures,
            combine=combine,
            upper_inclusive=bool(spec_tiers.get("upper_inclusive", True)),
        )
        for measure, _ in measures:
            if measure not in (node.get("tier") or {}):
                _fail(where, f"tier.{measure} scale is missing")
        amounts = node.get("amount") or {}
        tier_count = len([k for k in amounts if str(k).startswith("tier_")])
        expected = {f"tier_{i}" for i in range(1, tier_count + 1)}
        if not tier_count or expected != {
            k for k in amounts if str(k).startswith("tier_")
        }:
            _fail(where, "amount must have tier_1 to tier_N")

    label = metadata.get("label") or f"{body} {fee}".replace("_", " ")
    return Row(
        body=body,
        fee=fee,
        path=where,
        shape=shape,
        total=total,
        payee=str(spec["payee"]),
        nations=nations,
        label=str(label),
        description=str(node.get("description") or label),
        conditions=_pairs(spec.get("conditions"), where, "conditions"),
        units_variable=units_variable,
        units_input=units_input,
        tiers=tiers,
        variable=variable,
        tier_count=tier_count,
        references=tuple(dict.fromkeys(_references(node))),
    )


def parse_body(body: str, content: dict, prefix: str) -> List[Row]:
    if not isinstance(content, dict):
        raise FeeTableError(f"{prefix}.{body}: a body file must be a mapping")
    return [
        parse_row(body, fee, node, prefix)
        for fee, node in content.items()
        if fee not in NODE_KEYS
    ]


@lru_cache(maxsize=None)
def read_table(table_dir: str, prefix: str) -> Tuple[Row, ...]:
    """Every row of the fee table in ``table_dir``, in file then row order."""
    rows: List[Row] = []
    for path in sorted(Path(table_dir).glob("*.yaml")):
        if path.stem == "index":
            continue
        with open(path) as file:
            content = yaml.load(file, Loader=TableLoader) or {}
        rows.extend(parse_body(path.stem, content, prefix))
    return tuple(rows)
