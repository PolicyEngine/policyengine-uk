"""Thin PolicyEngine-UK adapter over ``microcosm-geo``'s UK Output Area spine.

All spine loading, set-intersection constraint resolution, conflict validation,
and vectorized OA lookup live in the engine-agnostic ``microcosm-geo`` package
so ``policyengine-uk``, ``policyengine.py``, the Household API, and future
Axiom share the exact same geography spine with zero duplication.
"""

from __future__ import annotations

from collections.abc import Mapping
from functools import lru_cache
from typing import Any

import numpy as np
from microcosm.geo.countries.uk import (
    UK_CONSTRAINT_VARIABLES,
    UK_DERIVED_VARIABLES,
    UKGeographyResolver,
    UKOutputAreaAttributes,
    load_uk_spine,
)
from microcosm.geo.spine import GeographyConflictError, ResolvedGeography

UK_GEOGRAPHY_CONSTRAINT_VARIABLES = UK_CONSTRAINT_VARIABLES
UK_REDUNDANT_DERIVED_INPUTS = UK_DERIVED_VARIABLES


@lru_cache(maxsize=1)
def _uk_resolver() -> UKGeographyResolver:
    return UKGeographyResolver()


def load_oa_spine():
    """Load the packaged UK Output Area spine via ``microcosm-geo``."""
    return load_uk_spine()


@lru_cache(maxsize=1)
def default_uk_oa_code() -> str:
    """First populated Output Area in London (default UK household anchor)."""
    return _uk_resolver().default_anchor()


def lookup_oas(oa_codes: np.ndarray) -> UKOutputAreaAttributes:
    """Vectorized O(log N) lookup of derived UK attributes for OA codes."""
    return _uk_resolver().lookup(oa_codes)


def enum_array_to_names(values: Any, enum_cls: Any) -> np.ndarray:
    """Convert any EnumArray, int-code array, or Enum member array to member names."""
    if hasattr(values, "decode_to_str"):
        return np.asarray(values.decode_to_str(), dtype=str)
    arr = np.asarray(values)
    if np.issubdtype(arr.dtype, np.integer):
        names = np.asarray(enum_cls._member_names_, dtype=str)
        return names[arr.astype(int)]
    out = []
    for v in arr.tolist():
        if hasattr(v, "name"):
            out.append(str(v.name))
        elif isinstance(v, bytes):
            out.append(v.decode("utf-8"))
        else:
            out.append(str(v))
    return np.asarray(out, dtype=str)


def latest_stored_enum_names(
    holder: Any,
    period: Any,
    branch_name: str,
    enum_cls: Any,
) -> np.ndarray | None:
    """Return member names from the latest stored prior period (for legacy carry-forward)."""
    candidates = sorted(
        (p for p in holder.get_known_periods() if p.start < period.start),
        key=lambda p: p.start,
        reverse=True,
    )
    for known_period in candidates:
        values = holder.get_array(known_period, branch_name)
        if values is not None:
            return enum_array_to_names(values, enum_cls)
    return None


def resolve_oa_code(constraints: Mapping[str, Any]) -> ResolvedGeography:
    """Resolve any compatible subset of UK household geographic inputs to one OA."""
    return _uk_resolver().resolve(constraints)


def _period_to_year_str(period_key: Any) -> str | None:
    text = str(period_key).strip()
    if len(text) >= 4 and text[:4].isdigit():
        return text[:4]
    return None


def _situation_default_year(
    situation: Mapping[str, Any], default_period: Any
) -> str | None:
    if default_period is not None:
        year = _period_to_year_str(default_period)
        if year is not None:
            return year
    for entity_key in ("households", "people", "benunits"):
        entities = situation.get(entity_key)
        if not isinstance(entities, dict):
            continue
        for entity_data in entities.values():
            if not isinstance(entity_data, dict):
                continue
            for var_name, val in entity_data.items():
                if var_name == "members" or not isinstance(val, dict):
                    continue
                for p_key in val:
                    year = _period_to_year_str(p_key)
                    if year is not None:
                        return year
    return None


def resolve_situation_geography(
    situation: dict[str, Any],
    default_period: Any = None,
) -> dict[str, Any]:
    """Resolve household geographic inputs in a UK situation dict to ``oa_code``."""
    households = situation.get("households")
    if not isinstance(households, dict) or not households:
        return situation

    axis_geo_vars: set[str] = set()
    axes = situation.get("axes")
    if isinstance(axes, list):
        for group in axes:
            if isinstance(group, list):
                for ax in group:
                    if isinstance(ax, dict):
                        name = ax.get("name")
                        if name in UK_GEOGRAPHY_CONSTRAINT_VARIABLES:
                            axis_geo_vars.add(name)

    fallback_year = _situation_default_year(situation, default_period)

    for hh_data in households.values():
        if not isinstance(hh_data, dict):
            continue
        supplied_geo_keys = [
            k
            for k in hh_data
            if k in UK_GEOGRAPHY_CONSTRAINT_VARIABLES and k not in axis_geo_vars
        ]
        if not supplied_geo_keys:
            if not axis_geo_vars and fallback_year is not None:
                hh_data["oa_code"] = {fallback_year: default_uk_oa_code()}
            continue

        period_constraints: dict[str, dict[str, Any]] = {}
        scalar_constraints: dict[str, Any] = {}
        for key in supplied_geo_keys:
            raw_val = hh_data[key]
            if isinstance(raw_val, dict):
                for p_key, p_val in raw_val.items():
                    y_str = _period_to_year_str(p_key) or str(p_key)
                    year_dict = period_constraints.setdefault(y_str, {})
                    if key in year_dict and year_dict[key] != p_val:
                        raise GeographyConflictError(
                            f"Conflicting {key} values within year {y_str}: "
                            f"{year_dict[key]!r} vs {p_val!r}."
                        )
                    year_dict[key] = p_val
            else:
                scalar_constraints[key] = raw_val

        if period_constraints and scalar_constraints:
            for p_dict in period_constraints.values():
                for k, v in scalar_constraints.items():
                    p_dict.setdefault(k, v)
            scalar_constraints = {}

        if not period_constraints and scalar_constraints:
            p_key = fallback_year if fallback_year is not None else "__scalar__"
            period_constraints[p_key] = scalar_constraints

        if not period_constraints:
            continue

        resolved_oas: dict[str, str] = {}
        for p_str, p_constraints in period_constraints.items():
            resolved = resolve_oa_code(p_constraints)
            resolved_oas[p_str] = resolved.anchor

        if "__scalar__" in resolved_oas:
            hh_data["oa_code"] = resolved_oas["__scalar__"]
        else:
            existing = hh_data.get("oa_code")
            if isinstance(existing, dict):
                merged = {
                    (_period_to_year_str(k) or str(k)): v for k, v in existing.items()
                }
                merged.update(resolved_oas)
                hh_data["oa_code"] = merged
            else:
                hh_data["oa_code"] = resolved_oas

        for key in supplied_geo_keys:
            if key == "oa_code":
                continue
            if key in UK_REDUNDANT_DERIVED_INPUTS:
                hh_data.pop(key, None)

    return situation


def resolve_simulation_geography(simulation) -> None:
    """Resolve flat (build_from_variables) UK simulation geography inputs to oa_code."""
    if getattr(simulation, "dataset", None) is not None and not getattr(
        simulation, "_from_situation", True
    ):
        return

    known_by_var: dict[str, list] = {}
    for var_name in UK_GEOGRAPHY_CONSTRAINT_VARIABLES:
        if var_name not in simulation.tax_benefit_system.variables:
            continue
        holder = simulation.get_holder(var_name)
        periods = list(holder.get_known_periods())
        if periods:
            known_by_var[var_name] = periods

    if set(known_by_var) == {"oa_code"} or not known_by_var:
        return

    row_constraints_by_year: dict[str, list[dict[str, Any]]] = {}
    n_households = simulation.household.count

    for var_name, periods in known_by_var.items():
        holder = simulation.get_holder(var_name)
        for p in periods:
            y_str = _period_to_year_str(p)
            if y_str is None:
                continue
            arr = holder.get_array(p)
            if arr is None:
                continue
            if hasattr(arr, "decode_to_str"):
                vals = arr.decode_to_str().tolist()
            else:
                vals = np.asarray(arr).tolist()
            rows = row_constraints_by_year.setdefault(
                y_str, [{} for _ in range(n_households)]
            )
            for idx in range(min(n_households, len(vals))):
                if var_name in rows[idx] and rows[idx][var_name] != vals[idx]:
                    raise GeographyConflictError(
                        f"Conflicting {var_name} values within year {y_str}: "
                        f"{rows[idx][var_name]!r} vs {vals[idx]!r}."
                    )
                rows[idx][var_name] = vals[idx]

    for y_str, rows in row_constraints_by_year.items():
        resolved_oas = [resolve_oa_code(row_dict).anchor for row_dict in rows]
        simulation.set_input("oa_code", y_str, np.array(resolved_oas, dtype=str))
        for var_name, periods in known_by_var.items():
            if var_name == "oa_code" or var_name not in UK_REDUNDANT_DERIVED_INPUTS:
                continue
            holder = simulation.get_holder(var_name)
            for p in periods:
                if _period_to_year_str(p) == y_str:
                    holder.delete_arrays(p)


def sync_post_init_geography_input(
    simulation,
    super_set_input,
    variable_name: str,
    period: Any,
    value: Any,
) -> None:
    """Keep ``oa_code`` synchronized when a caller mutates geography via ``set_input``."""
    if variable_name not in UK_GEOGRAPHY_CONSTRAINT_VARIABLES:
        return
    if getattr(simulation, "_syncing_geo_input", False):
        return
    from policyengine_uk.microsimulation import Microsimulation

    if isinstance(simulation, Microsimulation):
        return

    from policyengine_core import periods as pe_periods

    y_str = _period_to_year_str(period)
    if y_str is None:
        return
    p_obj = pe_periods.period(y_str)
    n_hh = simulation.household.count
    arr = np.asarray(value)
    vals = [arr.item()] * n_hh if arr.ndim == 0 else arr.tolist()
    if len(vals) < n_hh:
        vals = vals + [vals[-1]] * (n_hh - len(vals)) if vals else [""] * n_hh

    resolved_oas = [resolve_oa_code({variable_name: v}).anchor for v in vals[:n_hh]]

    simulation._syncing_geo_input = True
    try:
        super_set_input("oa_code", y_str, np.array(resolved_oas, dtype=str))
        for var_to_clear in UK_REDUNDANT_DERIVED_INPUTS:
            if var_to_clear not in simulation.tax_benefit_system.variables:
                continue
            holder = simulation.get_holder(var_to_clear)
            holder.delete_arrays(p_obj)
    finally:
        simulation._syncing_geo_input = False


_UK_GEOGRAPHY_SYNC_INSTALLED = False


def install_geography_spine_sync() -> None:
    """Hook ``SimulationBuilder.build_from_variables`` for flat UK YAML tests."""
    global _UK_GEOGRAPHY_SYNC_INSTALLED
    if _UK_GEOGRAPHY_SYNC_INSTALLED:
        return
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    original_build_from_variables = SimulationBuilder.build_from_variables

    def wrapped_build_from_variables(
        self, tax_benefit_system, input_dict, simulation=None
    ):
        sim = original_build_from_variables(
            self, tax_benefit_system, input_dict, simulation
        )
        if getattr(tax_benefit_system, "_uk_geography_spine", False):
            resolve_simulation_geography(sim)
        return sim

    SimulationBuilder.build_from_variables = wrapped_build_from_variables
    _UK_GEOGRAPHY_SYNC_INSTALLED = True


__all__ = [
    "GeographyConflictError",
    "ResolvedGeography",
    "UK_GEOGRAPHY_CONSTRAINT_VARIABLES",
    "UK_REDUNDANT_DERIVED_INPUTS",
    "default_uk_oa_code",
    "install_geography_spine_sync",
    "load_oa_spine",
    "lookup_oas",
    "resolve_oa_code",
    "resolve_simulation_geography",
    "resolve_situation_geography",
]
