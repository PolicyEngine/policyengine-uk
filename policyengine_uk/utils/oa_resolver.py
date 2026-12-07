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
    if text.startswith("year:") and len(text) >= 9 and text[5:9].isdigit():
        return text[5:9]
    if len(text) >= 4 and text[:4].isdigit():
        return text[:4]
    try:
        from policyengine_core import periods as pe_periods

        return str(pe_periods.period(period_key).start.year)
    except Exception:
        return None


def _canonical_single_uk_constraint(key: str, value: Any) -> Any:
    from microcosm.geo.countries.uk import _normalize_uk_constraints

    return _normalize_uk_constraints(load_oa_spine(), {key: value})


def effective_oa_code(household: Any, period: Any) -> np.ndarray:
    """Return ``oa_code`` for ``period``, carrying forward each row's latest prior OA."""
    current = np.asarray(household("oa_code", period)).astype(str)
    empty = current == ""
    if not empty.any():
        return current
    holder = household.simulation.get_holder("oa_code")
    branch_name = household.simulation.branch_name
    prior_periods = sorted(
        (p for p in holder.get_known_periods() if p.start < period.start),
        key=lambda p: p.start,
        reverse=True,
    )
    if not prior_periods:
        return current
    out = current.astype(object).copy()
    for kp in prior_periods:
        vals = holder.get_array(kp, branch_name)
        if vals is None:
            continue
        prior = np.asarray(vals).astype(str)
        fill = (out == "") & (prior != "")
        if fill.any():
            out[fill] = prior[fill]
        if not (out == "").any():
            break
    return out.astype(str)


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

    # Collect ONLY years where at least one household explicitly supplies a
    # geography constraint (not years that only supply non-geo inputs like
    # employment_income) so implicitly carried future years are never frozen
    # as explicit inputs.
    explicit_geo_years: set[str] = set()
    for hh_data in households.values():
        if not isinstance(hh_data, dict):
            continue
        for k, raw_val in hh_data.items():
            if k not in UK_GEOGRAPHY_CONSTRAINT_VARIABLES or k in axis_geo_vars:
                continue
            if isinstance(raw_val, dict):
                for p_key in raw_val:
                    y_str = _period_to_year_str(p_key)
                    if y_str is not None:
                        explicit_geo_years.add(y_str)
    sorted_years = sorted(explicit_geo_years)

    axis_targeted_hh_indices: set[int] = set()
    if isinstance(axes, list):
        for group in axes:
            if isinstance(group, list):
                for ax in group:
                    if (
                        isinstance(ax, dict)
                        and ax.get("name") in UK_GEOGRAPHY_CONSTRAINT_VARIABLES
                    ):
                        axis_targeted_hh_indices.add(int(ax.get("index", 0)))

    for hh_idx, hh_data in enumerate(households.values()):
        if not isinstance(hh_data, dict):
            continue
        supplied_geo_keys = [
            k
            for k in hh_data
            if k in UK_GEOGRAPHY_CONSTRAINT_VARIABLES and k not in axis_geo_vars
        ]
        if axis_geo_vars and hh_idx in axis_targeted_hh_indices:
            # Validate any fixed non-axis geography constraints on axis-targeted
            # households immediately; per-axis-point OA resolution runs in
            # resolve_simulation_geography once SimulationBuilder expands axes.
            for key in supplied_geo_keys:
                raw_val = hh_data[key]
                if isinstance(raw_val, dict):
                    for p_val in raw_val.values():
                        resolve_oa_code({key: p_val})
                else:
                    resolve_oa_code({key: raw_val})
            continue
        if not supplied_geo_keys:
            default_years = (
                sorted_years
                if sorted_years
                else ([fallback_year] if fallback_year is not None else [])
            )
            if default_years:
                default_oa = default_uk_oa_code()
                hh_data["oa_code"] = {y: default_oa for y in default_years}
            continue

        period_constraints: dict[str, dict[str, Any]] = {}
        scalar_constraints: dict[str, Any] = {}
        for key in supplied_geo_keys:
            raw_val = hh_data[key]
            if isinstance(raw_val, dict):
                for p_key, p_val in raw_val.items():
                    y_str = _period_to_year_str(p_key) or str(p_key)
                    year_dict = period_constraints.setdefault(y_str, {})
                    if key in year_dict and _canonical_single_uk_constraint(
                        key, year_dict[key]
                    ) != _canonical_single_uk_constraint(key, p_val):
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
            merged = (
                {(_period_to_year_str(k) or str(k)): v for k, v in existing.items()}
                if isinstance(existing, dict)
                else {}
            )
            merged.update(resolved_oas)
            # Carry forward each household's latest prior-year OA into later years
            # present in the situation so multi-household sparse inputs stay aligned.
            if sorted_years and merged:
                last_oa: str | None = None
                for y in sorted_years:
                    if y in merged:
                        last_oa = merged[y]
                    elif last_oa is not None:
                        merged[y] = last_oa
            hh_data["oa_code"] = merged

        for key in supplied_geo_keys:
            if key == "oa_code":
                continue
            if key in UK_REDUNDANT_DERIVED_INPUTS:
                hh_data.pop(key, None)

    return situation


def _forget_input_key(simulation, holder, period, branch_name: str) -> None:
    """Delete stored array for ``(branch_name, period)`` and forget its input key."""
    holder.delete_arrays(period, branch_name)
    input_keys = getattr(simulation, "_user_input_keys", None)
    if input_keys is None:
        return
    from policyengine_core.periods import ETERNITY
    from policyengine_core.periods import period as to_period

    eternal_period = to_period(ETERNITY)
    var_name = holder.variable.name

    def still_stored(key):
        name, input_branch, input_period = key
        if name != var_name:
            return True
        storage_period = (
            eternal_period if holder._memory_storage.is_eternal else input_period
        )
        return f"{input_branch}:{storage_period}" in holder._memory_storage._arrays or (
            holder._disk_storage is not None
            and f"{input_branch}_{storage_period}" in holder._disk_storage._files
        )

    simulation._user_input_keys = {key for key in input_keys if still_stored(key)}


def resolve_simulation_geography(
    simulation,
    *,
    axis_var_targets: Mapping[str, set[int]] | None = None,
    proto_hh_count: int | None = None,
    proto_supplied_vars: Mapping[int, set[str]] | None = None,
    default_period: Any = None,
) -> None:
    """Resolve flat (build_from_variables) or axis-expanded UK geography inputs to oa_code."""
    if getattr(simulation, "built_from_dataset", False):
        return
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

    if not known_by_var:
        # Auto-created UK household (e.g. situation omitted "households") with
        # no geography inputs: anchor to the default populated London OA so
        # behavior matches an explicitly named unconstrained household.
        y_str = _period_to_year_str(
            default_period
            if default_period is not None
            else getattr(simulation, "default_input_period", None)
        )
        if y_str is None:
            for pop in simulation.populations.values():
                for holder in pop._holders.values():
                    for kp in holder.get_known_periods():
                        cand = _period_to_year_str(kp)
                        if cand is not None:
                            y_str = cand
                            break
                    if y_str is not None:
                        break
                if y_str is not None:
                    break
        if y_str is not None and simulation.household.count > 0:
            simulation.set_input(
                "oa_code",
                y_str,
                np.array(
                    [default_uk_oa_code()] * simulation.household.count, dtype=str
                ),
            )
        return

    if set(known_by_var) == {"oa_code"}:
        # Validate and canonicalize explicit oa_code inputs (e.g. lowercase
        # "s00135307" -> "S00135307") even when no other geo vars are set.
        holder = simulation.get_holder("oa_code")
        for p in known_by_var["oa_code"]:
            arr = holder.get_array(p)
            if arr is None:
                continue
            raw_list = np.asarray(arr).tolist()
            normalized: list[str] = []
            changed = False
            for raw in raw_list:
                text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
                stripped = text.strip()
                if stripped:
                    canonical = resolve_oa_code({"oa_code": stripped}).anchor
                    normalized.append(canonical)
                    if canonical != text:
                        changed = True
                else:
                    normalized.append("")
            if changed:
                simulation.set_input("oa_code", p, np.array(normalized, dtype=str))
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
                # On multi-household axes, Core fills untargeted prototype
                # households in the axis variable array with the variable's
                # default (e.g. Region.LONDON). Ignore that Core-filled default
                # for rows whose prototype household was neither targeted by
                # that axis nor explicitly supplied that variable.
                if axis_var_targets and proto_hh_count and var_name in axis_var_targets:
                    proto_idx = idx % proto_hh_count
                    targeted = proto_idx in axis_var_targets[var_name]
                    explicitly_supplied = (
                        proto_supplied_vars is not None
                        and var_name in proto_supplied_vars.get(proto_idx, ())
                    )
                    if not targeted and not explicitly_supplied:
                        continue
                if var_name in rows[idx] and _canonical_single_uk_constraint(
                    var_name, rows[idx][var_name]
                ) != _canonical_single_uk_constraint(var_name, vals[idx]):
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
                    _forget_input_key(simulation, holder, p, simulation.branch_name)


def prepare_post_init_geography_input(
    simulation,
    variable_name: str,
    period: Any,
    value: Any,
) -> dict[str, Any] | None:
    """Validate and resolve a post-init UK geography ``set_input`` BEFORE mutation.

    Raises :class:`GeographyConflictError` before writing if invalid, and keeps
    an existing valid ``oa_code`` when it already satisfies the new constraint
    (e.g. setting ``region='LONDON'`` on a Westminster household).
    """
    if variable_name not in UK_GEOGRAPHY_CONSTRAINT_VARIABLES:
        return None
    if getattr(simulation, "_syncing_geo_input", False):
        return None
    if getattr(simulation, "_loading_dataset", False):
        return None

    from policyengine_core import periods as pe_periods

    y_str = _period_to_year_str(period)
    if y_str is None:
        return None
    p_obj = pe_periods.period(y_str)
    n_hh = simulation.household.count
    arr = np.asarray(value)
    vals = [arr.item()] * n_hh if arr.ndim == 0 else arr.tolist()
    if len(vals) < n_hh:
        vals = vals + [vals[-1]] * (n_hh - len(vals)) if vals else [""] * n_hh

    existing_oas: list[str] = [""] * n_hh
    oa_holder = simulation.get_holder("oa_code")
    oa_candidates = sorted(
        (kp for kp in oa_holder.get_known_periods() if kp.start <= p_obj.start),
        key=lambda kp: kp.start,
        reverse=True,
    )
    for kp in oa_candidates:
        oa_arr = oa_holder.get_array(kp, simulation.branch_name)
        if oa_arr is not None:
            existing_oas = [
                (v.decode("utf-8") if isinstance(v, bytes) else str(v)).strip()
                for v in np.asarray(oa_arr).tolist()[:n_hh]
            ]
            break

    resolved_oas: list[str] = []
    for idx, v in enumerate(vals[:n_hh]):
        cur_oa = existing_oas[idx] if idx < len(existing_oas) else ""
        if variable_name != "oa_code" and cur_oa:
            try:
                resolved_oas.append(
                    resolve_oa_code({"oa_code": cur_oa, variable_name: v}).anchor
                )
                continue
            except GeographyConflictError:
                pass
        resolved_oas.append(resolve_oa_code({variable_name: v}).anchor)

    return {
        "variable_name": variable_name,
        "year_str": y_str,
        "period": p_obj,
        "resolved_oas": resolved_oas,
    }


def apply_post_init_geography_input(
    simulation,
    super_set_input,
    prepared: dict[str, Any] | None,
) -> None:
    """Apply resolved ``oa_code`` and invalidate stale calculated caches >= period."""
    if prepared is None:
        return
    from policyengine_core.periods import ETERNITY

    y_str = prepared["year_str"]
    p_obj = prepared["period"]
    resolved_oas: list[str] = prepared["resolved_oas"]
    branch = simulation.branch_name
    visible_branches = set(simulation._get_visible_branch_names())

    simulation._syncing_geo_input = True
    try:
        super_set_input("oa_code", y_str, np.array(resolved_oas, dtype=str))
        for var_to_clear in UK_REDUNDANT_DERIVED_INPUTS:
            if var_to_clear not in simulation.tax_benefit_system.variables:
                continue
            holder = simulation.get_holder(var_to_clear)
            for kb in visible_branches:
                _forget_input_key(simulation, holder, p_obj, kb)
        # Invalidate all non-input calculated caches at or after the edited
        # period without deleting explicit future-year oa_code anchors or
        # post-init non-geography inputs (e.g. employment_income).
        input_keys = {
            k
            for k in getattr(simulation, "_user_input_keys", set())
            if k[1] in visible_branches
        }
        eternal_inputs = {(n, b) for n, b, _ in input_keys}
        for pop in simulation.populations.values():
            for var_name, holder in pop._holders.items():
                var = holder.variable
                is_formula_var = bool(var.formulas or var.adds or var.subtracts)
                if (
                    not is_formula_var
                    and var_name not in UK_GEOGRAPHY_CONSTRAINT_VARIABLES
                ):
                    continue
                eternal = var.definition_period == ETERNITY
                for kb, kp in list(holder.get_known_branch_periods()):
                    if kb not in visible_branches:
                        continue
                    if not eternal and kp.start < p_obj.start:
                        continue
                    if (
                        var_name == "oa_code"
                        and kp.start == p_obj.start
                        and kb == branch
                    ):
                        continue
                    is_inp = (
                        (var_name, kb) in eternal_inputs
                        if eternal
                        else (var_name, kb, kp) in input_keys
                    )
                    if is_inp:
                        continue
                    holder._memory_storage._arrays.pop(f"{kb}:{kp}", None)
                    if holder._disk_storage is not None:
                        holder._disk_storage._files.pop(f"{kb}_{kp}", None)
        if getattr(simulation, "_fast_cache", None) is not None:
            simulation._fast_cache = {}
    finally:
        simulation._syncing_geo_input = False


_UK_GEOGRAPHY_SYNC_INSTALLED = False


def _extract_uk_axis_context(
    input_dict: Any,
) -> tuple[dict[str, set[int]], int | None, dict[int, set[str]]]:
    """Extract per-variable axis target household indices and prototype supplied vars."""
    axis_var_targets: dict[str, set[int]] = {}
    proto_supplied_vars: dict[int, set[str]] = {}
    proto_hh_count: int | None = None
    if not isinstance(input_dict, Mapping):
        return axis_var_targets, proto_hh_count, proto_supplied_vars
    households = input_dict.get("households")
    if isinstance(households, Mapping) and households:
        proto_hh_count = len(households)
        for idx, hh_data in enumerate(households.values()):
            if isinstance(hh_data, Mapping):
                proto_supplied_vars[idx] = {
                    k for k in hh_data if k in UK_GEOGRAPHY_CONSTRAINT_VARIABLES
                }
    axes = input_dict.get("axes")
    if isinstance(axes, list):
        for group in axes:
            if isinstance(group, list):
                for ax in group:
                    if isinstance(ax, Mapping):
                        name = ax.get("name")
                        if name in UK_GEOGRAPHY_CONSTRAINT_VARIABLES:
                            axis_var_targets.setdefault(name, set()).add(
                                int(ax.get("index", 0))
                            )
    return axis_var_targets, proto_hh_count, proto_supplied_vars


def install_geography_spine_sync() -> None:
    """Hook ``SimulationBuilder`` for flat UK YAML tests, axes, and auto-created households."""
    global _UK_GEOGRAPHY_SYNC_INSTALLED
    if _UK_GEOGRAPHY_SYNC_INSTALLED:
        return
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    original_build_from_variables = SimulationBuilder.build_from_variables
    original_build_from_entities = SimulationBuilder.build_from_entities

    def wrapped_build_from_variables(
        self, tax_benefit_system, input_dict, simulation=None
    ):
        sim = original_build_from_variables(
            self, tax_benefit_system, input_dict, simulation
        )
        if getattr(tax_benefit_system, "_uk_geography_spine", False):
            resolve_simulation_geography(sim, default_period=self.default_period)
        return sim

    def wrapped_build_from_entities(
        self, tax_benefit_system, input_dict, simulation=None
    ):
        axis_var_targets, proto_hh_count, proto_supplied_vars = (
            _extract_uk_axis_context(input_dict)
        )
        sim = original_build_from_entities(
            self, tax_benefit_system, input_dict, simulation
        )
        if getattr(tax_benefit_system, "_uk_geography_spine", False):
            resolve_simulation_geography(
                sim,
                axis_var_targets=axis_var_targets or None,
                proto_hh_count=proto_hh_count,
                proto_supplied_vars=proto_supplied_vars or None,
                default_period=self.default_period,
            )
        return sim

    SimulationBuilder.build_from_variables = wrapped_build_from_variables
    SimulationBuilder.build_from_entities = wrapped_build_from_entities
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
