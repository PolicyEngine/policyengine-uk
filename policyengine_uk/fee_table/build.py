"""Make the variables of a fee table.

``build_fee_variables`` reads the rows of a fee table folder and returns,
by name, the variable classes the rows need:

* ``<entity>_fee_units__<body>__<fee>``: the count or base of a row whose
  units are an input (default 0, or 1 where the row's ``default_where``
  conditions hold);
* ``<entity>_fee__<body>__<fee>``: what the row charges the entity;
* ``<entity>_fee_body__<body>``: a memo of everything one body charges,
  which no total adds;
* one total per name the rows give in ``total``, adding the rows that name
  it and the variables of ``variable`` rows.

The engine depends on policyengine-core only. The country passes in the
entity, its region variable and the regions each nation covers, and the
labels of the totals. The loader must set ``module_name`` to its own
``__name__``: core registers only the classes whose ``__module__`` is the
module of the file it is loading.
"""

from functools import reduce
from typing import Dict, Mapping, Optional, Sequence

import numpy as np
from policyengine_core.periods import YEAR
from policyengine_core.variables import Variable

from . import shapes
from .schema import Row, read_table


def _node(parameters, period, path: str):
    return reduce(getattr, path.split("."), parameters(period))


def _matches(values, allowed) -> np.ndarray:
    """Whether each value is allowed: ``True`` for a bool variable, a list of
    names for an enum variable."""
    if allowed is True:
        return np.asarray(values, dtype=bool)
    if allowed is False:
        return ~np.asarray(values, dtype=bool)
    names = values.decode_to_str() if hasattr(values, "decode_to_str") else values
    allowed = allowed if isinstance(allowed, tuple) else (allowed,)
    return np.isin(np.asarray(names).astype(str), [str(a) for a in allowed])


def _region_names(nations: Sequence[str], nation_map) -> Optional[tuple]:
    """The region names a row applies in, or None for every region."""
    names = []
    for nation in nations:
        if nation not in nation_map:
            raise ValueError(f"unknown nation {nation!r}")
        regions = nation_map[nation]
        if regions is None:
            return None
        names.extend(regions)
    return tuple(names)


def _references(row: Row):
    return [dict(title=title, href=href) for title, href in row.references]


def _make(name: str, attributes: dict, module_name: str):
    attributes = dict(attributes)
    attributes["__module__"] = module_name
    return type(name, (Variable,), attributes)


def _units_input(row, prefix, entity, module_name):
    name = f"{prefix}_fee_units__{row.key}"
    spec = row.units_input
    attributes = dict(
        value_type=float,
        entity=entity,
        definition_period=YEAR,
        label=spec.label,
        documentation=(
            f"The count or base of the {row.label.lower()} "
            f"({row.path}). It is not computed: supply it."
            + (
                " It is 1 by default where "
                + ", ".join(f"{k} is {v}" for k, v in spec.default_where)
                + ", and 0 elsewhere."
                if spec.default_where
                else " It is 0 by default."
            )
        ),
        unit=spec.unit,
        hidden_input=True,
        metadata={"fee_table": {"row": row.path, "kind": "units"}},
    )
    if spec.default_where:
        conditions = spec.default_where

        def formula(entity_, period, parameters):
            met = np.ones(entity_.count, dtype=bool)
            for variable, allowed in conditions:
                met &= _matches(entity_(variable, period), allowed)
            return met.astype(float)

        attributes["formula"] = formula
    return name, _make(name, attributes, module_name)


def _row_formula(row: Row, units_name: str, region_variable, regions):
    def formula(entity_, period, parameters):
        p = _node(parameters, period, row.path)
        units = entity_(units_name, period)
        if row.shape == "flat":
            due = shapes.flat(p.amount, units)
        elif row.shape == "rate":
            exempt_below = p.exempt_below if "exempt_below" in list(p) else None
            due = shapes.rate(p.rate, units, exempt_below)
        elif row.shape == "share":
            due = shapes.share(p.total, units, p.sector_base)
        else:
            tiers = shapes.tier(
                [
                    getattr(p.tier, measure).calc(
                        entity_(variable, period),
                        right=row.tiers.upper_inclusive,
                    )
                    for measure, variable in row.tiers.measures
                ],
                row.tiers.combine,
            )
            amounts = [
                getattr(p.amount, f"tier_{i}") for i in range(1, row.tier_count + 1)
            ]
            due = shapes.banded(amounts, tiers, units)
        applies = np.full(entity_.count, bool(p.in_force))
        if regions is not None:
            applies &= _matches(entity_(region_variable, period), regions)
        for variable, allowed in row.conditions:
            applies &= _matches(entity_(variable, period), allowed)
        return np.where(applies, due, 0.0)

    return formula


def build_fee_variables(
    table_dir: str,
    entity,
    prefix: str,
    region_variable: str,
    nation_map: Mapping[str, Optional[Sequence[str]]],
    totals: Mapping[str, Mapping[str, str]],
    module_name: str,
    currency: str,
    parameter_prefix: str = "gov.fees",
) -> Dict[str, type]:
    """The variable classes for every row of the fee table in ``table_dir``.

    ``totals`` gives each total's ``label`` and ``documentation``; a row
    naming a total not in it is an error. ``nation_map`` gives the region
    names each nation in a row's ``nations`` covers, or None for no filter.
    ``currency`` is the unit of the results and totals.
    """
    rows = read_table(str(table_dir), parameter_prefix)
    variables: Dict[str, type] = {}
    terms_by_total: Dict[str, list] = {}
    terms_by_body: Dict[str, list] = {}
    payee_by_body: Dict[str, str] = {}
    for row in rows:
        if row.total not in totals:
            raise ValueError(
                f"{row.path}: total {row.total!r} is not one of "
                f"{', '.join(sorted(totals))}"
            )
        payee_by_body.setdefault(row.body, row.payee)
        if row.shape == "variable":
            term = row.variable
        else:
            if row.units_input is not None:
                units_name, units_class = _units_input(row, prefix, entity, module_name)
                variables[units_name] = units_class
            else:
                units_name = row.units_variable
            term = f"{prefix}_fee__{row.key}"
            variables[term] = _make(
                term,
                dict(
                    value_type=float,
                    entity=entity,
                    definition_period=YEAR,
                    label=row.label,
                    documentation=row.description,
                    unit=currency,
                    reference=_references(row),
                    metadata={"fee_table": {"row": row.path, "kind": "result"}},
                    formula=_row_formula(
                        row,
                        units_name,
                        region_variable,
                        _region_names(row.nations, nation_map),
                    ),
                ),
                module_name,
            )
        terms_by_total.setdefault(row.total, []).append(term)
        terms_by_body.setdefault(row.body, []).append(term)

    for total, terms in terms_by_total.items():
        variables[total] = _make(
            total,
            dict(
                value_type=float,
                entity=entity,
                definition_period=YEAR,
                label=totals[total]["label"],
                documentation=totals[total]["documentation"],
                unit=currency,
                adds=list(terms),
                metadata={"fee_table": {"kind": "total"}},
            ),
            module_name,
        )
    for body, terms in terms_by_body.items():
        name = f"{prefix}_fee_body__{body}"
        variables[name] = _make(
            name,
            dict(
                value_type=float,
                entity=entity,
                definition_period=YEAR,
                label=f"Levies and fees paid to {payee_by_body[body]}",
                documentation=(
                    f"Memo: everything in the fee table that "
                    f"{payee_by_body[body]} charges, across all totals. No "
                    "total adds it; the rows are already in their totals."
                ),
                unit=currency,
                adds=list(terms),
                metadata={"fee_table": {"kind": "body", "body": body}},
            ),
            module_name,
        )
    return variables
