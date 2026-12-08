"""Thin PolicyEngine-UK adapter over ``microcosm-geo``'s UK Output Area spine.

All spine loading, set-intersection constraint resolution, conflict validation,
and vectorized OA lookup live in the engine-agnostic ``microcosm-geo`` package
so ``policyengine-uk``, ``policyengine.py``, the Household API, and future
Axiom share the exact same geography spine with zero duplication.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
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


def canonicalize_uk_enum_name(enum_cls: Any, name: str) -> str:
    """Canonicalize supported UK geography aliases and display labels
    (e.g. 'Greater London' -> LONDON, 'Central London' -> CENTRAL_LONDON,
    'City of Edinburgh' -> CITY_OF_EDINBURGH) while preserving valid enum member names."""
    import re

    s = name.strip()
    if not s:
        return s
    members = getattr(enum_cls, "_member_map_", {})
    if s in members:
        return s
    upper = s.upper()
    if upper in members:
        return upper
    no_apos = s.replace("'", "").replace("\u2019", "")
    underscored = re.sub(r"[^A-Za-z0-9]+", "_", no_apos).strip("_").upper()
    if underscored in members:
        return underscored
    underscored_raw = re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_").upper()
    if underscored_raw in members:
        return underscored_raw
    for m_name, m_obj in members.items():
        val_str = str(getattr(m_obj, "value", "") or "").strip().upper()
        if val_str and val_str == upper:
            return m_name
    if getattr(enum_cls, "__name__", "") == "Region":
        from microcosm.geo.countries.uk import canonicalize_uk_region_name

        alias = canonicalize_uk_region_name(s)
        if alias and alias in members:
            return alias
    return s


def enum_array_to_names(
    values: Any,
    enum_cls: Any,
    *,
    error_cls: type[Exception] = GeographyConflictError,
) -> np.ndarray:
    """Convert any EnumArray, int-code array, or Enum member array to member names."""
    if hasattr(values, "decode_to_str"):
        return np.asarray(values.decode_to_str(), dtype=str)
    import pandas as pd

    if isinstance(values, (pd.Series, pd.Index, pd.api.extensions.ExtensionArray)):
        arr = values.to_numpy(dtype=object, na_value=None)
    else:
        arr = np.asarray(values)
    names = np.asarray(enum_cls._member_names_, dtype=str)
    n_members = len(names)
    na_fill = "UNKNOWN" if "UNKNOWN" in getattr(enum_cls, "_member_map_", {}) else ""
    if np.issubdtype(arr.dtype, np.integer):
        int_arr = arr.astype(int)
        if int_arr.size > 0 and ((int_arr < 0).any() or (int_arr >= n_members).any()):
            bad = int_arr[(int_arr < 0) | (int_arr >= n_members)].tolist()
            raise error_cls(
                f"Invalid {enum_cls.__name__} enum ordinal(s): {bad!r} "
                f"(expected 0..{n_members - 1})."
            )
        return names[int_arr]
    out = []
    for v in arr.tolist():
        if v is None or (not isinstance(v, (str, bytes)) and bool(pd.isna(v))):
            out.append(na_fill)
        elif hasattr(v, "name"):
            out.append(str(v.name))
        elif isinstance(v, (bool, np.bool_)):
            raise error_cls(f"Invalid boolean ordinal {v!r} for {enum_cls.__name__}.")
        elif isinstance(v, (int, np.integer)):
            iv = int(v)
            if iv < 0 or iv >= n_members:
                raise error_cls(
                    f"Invalid {enum_cls.__name__} enum ordinal {iv!r} "
                    f"(expected 0..{n_members - 1})."
                )
            out.append(str(names[iv]))
        elif isinstance(v, (float, np.floating)):
            if not np.isfinite(v) or float(v) != int(v):
                raise error_cls(
                    f"Invalid {enum_cls.__name__} enum ordinal {v!r} "
                    f"(expected 0..{n_members - 1})."
                )
            iv = int(v)
            if iv < 0 or iv >= n_members:
                raise error_cls(
                    f"Invalid {enum_cls.__name__} enum ordinal {iv!r} "
                    f"(expected 0..{n_members - 1})."
                )
            out.append(str(names[iv]))
        elif isinstance(v, bytes):
            s_b = canonicalize_uk_enum_name(enum_cls, v.decode("utf-8"))
            out.append(na_fill if (s_b == "" and na_fill == "UNKNOWN") else s_b)
        else:
            s_v = canonicalize_uk_enum_name(enum_cls, str(v))
            out.append(na_fill if (s_v == "" and na_fill == "UNKNOWN") else s_v)
    return np.asarray(out, dtype=str)


def normalize_nullable_uk_geo_input(variable_name: str, value: Any) -> Any:
    """Decode pandas nullable UK geography arrays (e.g. Int64 region with pd.NA) before NumPy/Core.

    Plain Python lists containing ``None`` (e.g. ``[None, "BELFAST"]``) are left
    untouched because post-init ``set_input`` treats ``None`` as "keep untouched row".
    """
    if variable_name not in UK_GEOGRAPHY_CONSTRAINT_VARIABLES:
        return value
    import pandas as pd

    is_pd_ext = isinstance(
        value, (pd.Series, pd.Index, pd.api.extensions.ExtensionArray)
    )
    enum_cls = _uk_enum_classes().get(variable_name)
    if not is_pd_ext:
        if (
            enum_cls is not None
            and isinstance(value, np.ndarray)
            and value.ndim >= 1
            and np.issubdtype(value.dtype, np.floating)
            and np.isnan(value).any()
        ):
            return enum_array_to_names(value, enum_cls).astype(object)
        return value

    arr = value.to_numpy(dtype=object, na_value=None)
    if enum_cls is not None:
        return enum_array_to_names(arr, enum_cls).astype(object)
    cleaned: list[str] = []
    for v in np.asarray(arr, dtype=object).tolist():
        if v is None or (not isinstance(v, (str, bytes)) and bool(pd.isna(v))):
            cleaned.append("")
        elif isinstance(v, bytes):
            cleaned.append(v.decode("utf-8"))
        else:
            cleaned.append(str(v))
    return np.array(cleaned, dtype=object)


def canonicalize_uk_constraint_pair(key: str, val: Any) -> tuple[str, str]:
    """Return canonical ``(constraint_key, canonical_value)`` using ``microcosm-geo``'s UK normalizer."""
    from microcosm.geo.countries.uk import (
        UK_COLUMN_ALIASES,
        _normalize_uk_constraints,
        load_uk_spine,
    )

    _legacy_to_public = {
        "legacy_local_authority": "local_authority",
        "legacy_local_authority_code": "local_authority_code",
    }
    try:
        items = _normalize_uk_constraints(load_uk_spine(None), {key: val})
        if items:
            col, norm_val = items[0]
            return _legacy_to_public.get(col, col), str(norm_val)
    except GeographyConflictError:
        pass
    col = UK_COLUMN_ALIASES.get(key, key)
    col = _legacy_to_public.get(col, col)
    s = (val.decode("utf-8") if isinstance(val, bytes) else str(val)).strip().upper()
    return col, s


def latest_stored_enum_names(
    holder: Any,
    period: Any,
    branch_name: str,
    enum_cls: Any,
    *,
    include_current: bool = False,
) -> np.ndarray | None:
    """Return member names from the latest stored explicit INPUT period (never calculated caches)."""
    simulation = getattr(holder, "simulation", None)
    input_keys = getattr(simulation, "_user_input_keys", None)
    is_input_fn = getattr(holder, "_is_input", None)
    var_name = holder.variable.name
    visible_branches = (
        simulation._get_visible_branch_names()
        if simulation is not None and hasattr(simulation, "_get_visible_branch_names")
        else (branch_name,)
    )
    candidates = sorted(
        (
            p
            for p in holder.get_known_periods()
            if (p.start <= period.start if include_current else p.start < period.start)
        ),
        key=lambda p: p.start,
        reverse=True,
    )
    result: list[str] | None = None
    for known_period in candidates:
        values = None
        for vb in visible_branches:
            arr = holder._get_array_from_storage(known_period, vb)
            if arr is None:
                continue
            is_stored_input = (
                input_keys is None or (var_name, vb, known_period) in input_keys
            ) and (is_input_fn is None or is_input_fn(known_period, vb))
            if is_stored_input:
                values = arr
            break
        if values is None:
            continue
        names = enum_array_to_names(values, enum_cls).tolist()
        if result is None:
            result = names
        else:
            for idx, (cur_v, prev_v) in enumerate(zip(result, names)):
                if (not cur_v or cur_v == "UNKNOWN") and prev_v and prev_v != "UNKNOWN":
                    result[idx] = prev_v
        if all(v and v != "UNKNOWN" for v in result):
            break
    if result is None or all(not v or v == "UNKNOWN" for v in result):
        return None
    return np.asarray(result, dtype=str)


@lru_cache(maxsize=1)
def _uk_enum_classes() -> dict[str, Any]:
    from policyengine_uk.variables.household.demographic.country import Country
    from policyengine_uk.variables.household.demographic.geography import Region
    from policyengine_uk.variables.household.demographic.locations import (
        BRMAName,
        LocalAuthority,
    )

    return {
        "region": Region,
        "country": Country,
        "local_authority": LocalAuthority,
        "brma": BRMAName,
    }


def decode_uk_enum_value(key: str, raw: Any) -> Any:
    """Decode numeric PolicyEngine-UK Enum indices (e.g. Region.SCOTLAND.index) to names."""
    if isinstance(raw, (int, np.integer)) and not isinstance(raw, bool):
        enum_cls = _uk_enum_classes().get(key)
        if enum_cls is not None:
            idx = int(raw)
            names = enum_cls._member_names_
            if 0 <= idx < len(names):
                return names[idx]
            raise GeographyConflictError(f"Unknown {key}={raw!r}.")
    return raw


_decode_uk_enum_value = decode_uk_enum_value


def resolve_oa_code(constraints: Mapping[str, Any]) -> ResolvedGeography:
    """Resolve any compatible subset of UK household geographic inputs to one OA."""
    decoded = {k: _decode_uk_enum_value(k, v) for k, v in constraints.items()}
    return _uk_resolver().resolve(decoded)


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

    if (
        isinstance(value, (float, np.floating))
        and np.isfinite(value)
        and float(value).is_integer()
    ):
        value = int(value)
    return _normalize_uk_constraints(
        load_oa_spine(), {key: _decode_uk_enum_value(key, value)}
    )


def effective_oa_code(household: Any, period: Any) -> np.ndarray:
    """Return ``oa_code`` for ``period``, carrying forward each row's latest prior OA.

    Stops carry-forward for any row that has an explicit move barrier at or
    between the prior OA period and ``period`` so a future legacy move (e.g.
    London -> Scotland) is never overwritten by an edited earlier-year OA.
    """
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
    raw_barriers = getattr(household.simulation, "_geo_barrier_slots", None) or {}
    raw_explicit_moves = (
        getattr(household.simulation, "_explicit_move_slots", None) or {}
    )
    barrier_slots: dict[str, set[int]] = {}
    for slot_map in (raw_barriers, raw_explicit_moves):
        for y_k, idxs in slot_map.items():
            if idxs:
                barrier_slots.setdefault(y_k, set()).update(idxs)
    period_y = _period_to_year_str(period)
    out = current.astype(object).copy()
    blocked = np.zeros(len(out), dtype=bool)
    if period_y and period_y in barrier_slots:
        for idx in barrier_slots[period_y]:
            if 0 <= idx < len(blocked):
                blocked[idx] = True
    for kp in prior_periods:
        kp_y = _period_to_year_str(kp)
        if barrier_slots and kp_y and period_y:
            for by, b_idxs in barrier_slots.items():
                if kp_y < by <= period_y:
                    for idx in b_idxs:
                        if 0 <= idx < len(blocked):
                            blocked[idx] = True
        vals = holder.get_array(kp, branch_name)
        if vals is not None:
            prior = np.asarray(vals).astype(str)
            fill = (out == "") & (prior != "") & (~blocked)
            if fill.any():
                out[fill] = prior[fill]
        if kp_y and kp_y in barrier_slots:
            for idx in barrier_slots[kp_y]:
                if 0 <= idx < len(blocked):
                    blocked[idx] = True
        if not ((out == "") & (~blocked)).any():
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


def _validate_uk_enum_axis(
    ax: Mapping[str, Any],
    group_counts: tuple[int, ...] = (),
) -> None:
    """Reject out-of-range UK enum axis ordinals BEFORE Core narrows them to int16."""
    name = ax.get("name")
    if not isinstance(name, str):
        return
    enum_cls = _uk_enum_classes().get(name)
    if enum_cls is None:
        return
    valid_indices = {item.index for item in enum_cls}
    max_idx = max(valid_indices)
    lo = ax.get("min")
    hi = ax.get("max")
    cnt = ax.get("count")
    pts: list[float] = []
    # Always validate explicit min/max bounds directly (Core uses the axis
    # group's count rather than an individual axis's count=1).
    for raw_v in (lo, hi):
        if raw_v is not None:
            if isinstance(raw_v, bool):
                raise GeographyConflictError(f"Invalid {name} axis bound {raw_v!r}.")
            try:
                f_v = float(raw_v)
            except (TypeError, ValueError):
                raise GeographyConflictError(f"Invalid {name} axis bound {raw_v!r}.")
            if not np.isfinite(f_v) or not f_v.is_integer():
                raise GeographyConflictError(
                    f"Non-integral {name} axis bound {raw_v!r} (valid integer 0..{max_idx})."
                )
            pts.append(f_v)
    if lo is not None and hi is not None:
        counts_to_check: set[int] = set()
        if cnt is not None:
            try:
                cnt_i = int(cnt)
                if cnt_i > 0:
                    counts_to_check.add(cnt_i)
            except (TypeError, ValueError):
                pass
        for gc in group_counts:
            if gc > 0:
                counts_to_check.add(gc)
        lo_i = int(float(lo))
        hi_i = int(float(hi))
        for cnt_i in counts_to_check:
            if cnt_i > 1 and (hi_i - lo_i) % (cnt_i - 1) != 0:
                raise GeographyConflictError(
                    f"Non-integral {name} axis step from {lo!r} to {hi!r} with count={cnt_i}."
                )
            step = 0 if cnt_i <= 1 else (hi_i - lo_i) // (cnt_i - 1)
            for k in range(cnt_i):
                pts.append(float(lo_i + k * step))
    for pt in pts:
        if (
            not np.isfinite(pt)
            or not pt.is_integer()
            or pt < 0
            or pt > max_idx
            or int(pt) not in valid_indices
        ):
            raise GeographyConflictError(
                f"Unknown {name} axis ordinal {pt!r} (valid integer 0..{max_idx})."
            )


def _extract_uk_axis_context(
    input_dict: Any,
    default_period: Any = None,
) -> tuple[
    dict[tuple[str, str], set[int]],
    dict[str, set[int]],
    int | None,
    dict[int, set[tuple[str, str]]],
]:
    """Extract period-scoped UK axis targets and prototype supplied vars."""
    axis_targets_by_var_year: dict[tuple[str, str], set[int]] = {}
    axis_targets_any_year: dict[str, set[int]] = {}
    proto_supplied_var_years: dict[int, set[tuple[str, str]]] = {}
    proto_hh_count: int | None = None
    if not isinstance(input_dict, Mapping):
        return (
            axis_targets_by_var_year,
            axis_targets_any_year,
            proto_hh_count,
            proto_supplied_var_years,
        )
    fallback_year = _situation_default_year(dict(input_dict), default_period)
    axes = input_dict.get("axes")
    if isinstance(axes, (list, tuple)):
        for group in axes:
            if isinstance(group, (list, tuple)):
                group_counts_list: list[int] = []
                for g_ax in group:
                    if isinstance(g_ax, Mapping) and g_ax.get("count") is not None:
                        try:
                            gc_i = int(g_ax["count"])
                            if gc_i > 0:
                                group_counts_list.append(gc_i)
                        except (TypeError, ValueError):
                            pass
                group_counts = tuple(group_counts_list)
                for ax in group:
                    if isinstance(ax, Mapping):
                        name = ax.get("name")
                        if name in UK_GEOGRAPHY_CONSTRAINT_VARIABLES:
                            _validate_uk_enum_axis(ax, group_counts=group_counts)
                            idx = int(ax.get("index", 0))
                            ax_year = (
                                _period_to_year_str(ax.get("period")) or fallback_year
                            )
                            if ax_year is not None:
                                axis_targets_by_var_year.setdefault(
                                    (name, ax_year), set()
                                ).add(idx)
                            else:
                                axis_targets_any_year.setdefault(name, set()).add(idx)

    targeted_hh_indices: set[int] = set()
    for idxs in axis_targets_by_var_year.values():
        targeted_hh_indices.update(idxs)
    for idxs in axis_targets_any_year.values():
        targeted_hh_indices.update(idxs)

    households = input_dict.get("households")
    if isinstance(households, Mapping) and households:
        proto_hh_count = len(households)
        for idx, hh_data in enumerate(households.values()):
            if not isinstance(hh_data, Mapping):
                continue
            supplied: set[tuple[str, str]] = set()
            is_targeted = idx in targeted_hh_indices
            for k, raw_val in hh_data.items():
                if k not in UK_GEOGRAPHY_CONSTRAINT_VARIABLES:
                    continue
                # Untargeted households have redundant derived inputs resolved
                # into oa_code and popped in resolve_situation_geography, except
                # split-BRMA overrides which keep an explicit brma.
                if not is_targeted and k in UK_REDUNDANT_DERIVED_INPUTS and k != "brma":
                    continue
                if isinstance(raw_val, Mapping):
                    for p_key in raw_val:
                        y_str = _period_to_year_str(p_key) or str(p_key)
                        supplied.add((k, y_str))
                elif fallback_year is not None:
                    supplied.add((k, fallback_year))
            proto_supplied_var_years[idx] = supplied
    return (
        axis_targets_by_var_year,
        axis_targets_any_year,
        proto_hh_count,
        proto_supplied_var_years,
    )


class _PreprocessedUKSituation(dict):
    """Marker dict subclass preventing double preprocessing across Core 3.34 and 3.40+."""


def _is_blank_uk_geo_value(var_name: str, val: Any) -> bool:
    if val is None:
        return True
    if isinstance(val, (bytes, np.bytes_)):
        val = val.decode("utf-8", errors="replace")
    if isinstance(val, (int, np.integer)) and not isinstance(val, bool):
        enum_cls = _uk_enum_classes().get(var_name)
        if enum_cls is not None:
            idx = int(val)
            names = enum_cls._member_names_
            if 0 <= idx < len(names):
                val = names[idx]
    if isinstance(val, str):
        stripped = val.strip()
        if not stripped or stripped.upper() == "UNKNOWN":
            return True
    return False


def resolve_situation_geography(
    situation: dict[str, Any],
    default_period: Any = None,
    *,
    inferred_slots_out: dict[str, set[int]] | None = None,
    inferred_brma_slots_out: dict[str, set[int]] | None = None,
    year_geo_constraints_out: dict[str, dict[int, dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Resolve household geographic inputs in a UK situation dict to ``oa_code``."""
    import copy

    situation = _PreprocessedUKSituation(copy.deepcopy(situation))
    situation._inferred_geo_slots = {}
    situation._inferred_brma_slots = {}
    situation._dataset_year_geo_constraints = {}
    households = situation.get("households")
    if not isinstance(households, dict) or not households:
        if inferred_slots_out is not None:
            inferred_slots_out.clear()
        if inferred_brma_slots_out is not None:
            inferred_brma_slots_out.clear()
        if year_geo_constraints_out is not None:
            year_geo_constraints_out.clear()
        return situation

    axis_vars_by_hh: dict[int, set[str]] = {}
    axis_targeted_hh_indices: set[int] = set()
    axes = situation.get("axes")
    if isinstance(axes, (list, tuple)):
        for group in axes:
            if isinstance(group, (list, tuple)):
                group_counts_list: list[int] = []
                for g_ax in group:
                    if isinstance(g_ax, Mapping) and g_ax.get("count") is not None:
                        try:
                            gc_i = int(g_ax["count"])
                            if gc_i > 0:
                                group_counts_list.append(gc_i)
                        except (TypeError, ValueError):
                            pass
                group_counts = tuple(group_counts_list)
                for ax in group:
                    if isinstance(ax, Mapping):
                        name = ax.get("name")
                        if name in UK_GEOGRAPHY_CONSTRAINT_VARIABLES:
                            _validate_uk_enum_axis(ax, group_counts=group_counts)
                            idx = int(ax.get("index", 0))
                            axis_vars_by_hh.setdefault(idx, set()).add(name)
                            axis_targeted_hh_indices.add(idx)

    fallback_year = _situation_default_year(situation, default_period)

    # Collect ONLY years where at least one household explicitly supplies a
    # non-blank geography constraint (including scalar constraints mapped to fallback_year).
    explicit_geo_years: set[str] = set()
    for hh_idx, hh_data in enumerate(households.values()):
        if not isinstance(hh_data, dict):
            continue
        hh_axis_vars = axis_vars_by_hh.get(hh_idx, set())
        for k, raw_val in hh_data.items():
            if k not in UK_GEOGRAPHY_CONSTRAINT_VARIABLES or k in hh_axis_vars:
                continue
            if isinstance(raw_val, dict):
                for p_key, p_val in raw_val.items():
                    if _is_blank_uk_geo_value(k, p_val):
                        continue
                    y_str = _period_to_year_str(p_key)
                    if y_str is not None:
                        explicit_geo_years.add(y_str)
            elif not _is_blank_uk_geo_value(k, raw_val) and fallback_year is not None:
                explicit_geo_years.add(fallback_year)
    sorted_years = sorted(explicit_geo_years)

    inferred_carry_slots: dict[str, set[int]] = {}
    split_brma_by_hh: dict[int, dict[str, str]] = {}
    explicit_brma_by_hh: dict[int, dict[str, str]] = {}
    year_geo_constraints: dict[str, dict[int, dict[str, Any]]] = {}

    for hh_idx, hh_data in enumerate(households.values()):
        if not isinstance(hh_data, dict):
            continue
        hh_axis_vars = axis_vars_by_hh.get(hh_idx, set())
        supplied_geo_keys = [
            k
            for k in hh_data
            if k in UK_GEOGRAPHY_CONSTRAINT_VARIABLES and k not in hh_axis_vars
        ]
        if hh_idx in axis_targeted_hh_indices:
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
            default_years = sorted(
                set(sorted_years)
                | ({fallback_year} if fallback_year is not None else set())
            )
            if default_years:
                default_oa = default_uk_oa_code()
                hh_data["oa_code"] = {y: default_oa for y in default_years}
                for y in default_years:
                    inferred_carry_slots.setdefault(y, set()).add(hh_idx)
            continue

        period_constraints: dict[str, dict[str, Any]] = {}
        scalar_constraints: dict[str, Any] = {}
        for key in supplied_geo_keys:
            raw_val = hh_data[key]
            if isinstance(raw_val, dict):
                for p_key, p_val in raw_val.items():
                    if _is_blank_uk_geo_value(key, p_val):
                        continue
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
            elif not _is_blank_uk_geo_value(key, raw_val):
                scalar_constraints[key] = raw_val

        # Scalar inputs in PolicyEngine belong to fallback_year (default_period),
        # NOT merged into other explicit years.
        if scalar_constraints:
            p_key = fallback_year if fallback_year is not None else "__scalar__"
            target_dict = period_constraints.setdefault(p_key, {})
            for k, v in scalar_constraints.items():
                if k in target_dict and _canonical_single_uk_constraint(
                    k, target_dict[k]
                ) != _canonical_single_uk_constraint(k, v):
                    raise GeographyConflictError(
                        f"Conflicting {k} values within year {p_key}: "
                        f"{target_dict[k]!r} vs {v!r}."
                    )
                target_dict[k] = v
            scalar_constraints = {}

        if not period_constraints:
            default_years = sorted(
                set(sorted_years)
                | ({fallback_year} if fallback_year is not None else set())
            )
            if default_years:
                default_oa = default_uk_oa_code()
                hh_data["oa_code"] = {y: default_oa for y in default_years}
                for y in default_years:
                    inferred_carry_slots.setdefault(y, set()).add(hh_idx)
            for key in supplied_geo_keys:
                if key == "oa_code":
                    continue
                if key in UK_REDUNDANT_DERIVED_INPUTS:
                    hh_data.pop(key, None)
            continue

        resolved_oas: dict[str, str] = {}
        split_brma_overrides: dict[str, str] = {}
        explicit_brma_chosen: dict[str, str] = {}
        for p_str, p_constraints in period_constraints.items():
            resolved = resolve_oa_code(p_constraints)
            resolved_oas[p_str] = resolved.anchor
            non_oa_c = {k: v for k, v in p_constraints.items() if k != "oa_code"}
            if non_oa_c and p_str != "__scalar__":
                year_geo_constraints.setdefault(p_str, {})[hh_idx] = dict(non_oa_c)
            if "brma" in p_constraints:
                primary_brma = str(
                    lookup_oas(np.array([resolved.anchor], dtype=str)).brma[0]
                )
                chosen_brma = resolved.attributes.get("brma")
                if chosen_brma:
                    explicit_brma_chosen[p_str] = str(chosen_brma)
                if chosen_brma and chosen_brma != primary_brma:
                    split_brma_overrides[p_str] = str(chosen_brma)

        if "__scalar__" in resolved_oas:
            hh_data["oa_code"] = resolved_oas["__scalar__"]
        else:
            existing = hh_data.get("oa_code")
            merged = (
                {
                    (_period_to_year_str(k) or str(k)): v
                    for k, v in existing.items()
                    if not _is_blank_uk_geo_value("oa_code", v)
                }
                if isinstance(existing, dict)
                else {}
            )
            merged.update(resolved_oas)
            # If the household only supplied future-year geography strictly
            # after fallback_year (e.g. region={2026: "SCOTLAND"} on a 2025
            # household), seed fallback_year with the default London OA so
            # earlier years stay anchored instead of turning blank "".
            if fallback_year is not None and merged:
                earliest_year = min(merged)
                if fallback_year < earliest_year:
                    merged[fallback_year] = default_uk_oa_code()
                    inferred_carry_slots.setdefault(fallback_year, set()).add(hh_idx)
            # Carry forward each household's latest prior-year OA into later years
            # present in the situation, recording inferred slots for post-init edits.
            if sorted_years and merged:
                last_oa: str | None = None
                for y in sorted_years:
                    if y in merged:
                        last_oa = merged[y]
                    elif last_oa is not None:
                        merged[y] = last_oa
                        inferred_carry_slots.setdefault(y, set()).add(hh_idx)
            hh_data["oa_code"] = merged

        if split_brma_overrides:
            split_brma_by_hh[hh_idx] = split_brma_overrides
        if explicit_brma_chosen:
            explicit_brma_by_hh[hh_idx] = explicit_brma_chosen

        for key in supplied_geo_keys:
            if key == "oa_code":
                continue
            if key in UK_REDUNDANT_DERIVED_INPUTS:
                hh_data.pop(key, None)

    from microcosm.geo.countries.uk import _uk_split_brma_maps

    oa_to_extra_init, _ = _uk_split_brma_maps(None)
    explicit_split_oa_periods: set[str] = set()
    if oa_to_extra_init and explicit_brma_by_hh:
        for hh_i, explicit_map in explicit_brma_by_hh.items():
            hh_d = list(households.values())[hh_i]
            oa_d = hh_d.get("oa_code") if isinstance(hh_d, dict) else None
            for p_k in explicit_map:
                if isinstance(oa_d, dict):
                    oa_here = str(oa_d.get(p_k, "") or "").strip().upper()
                elif isinstance(oa_d, str):
                    oa_here = oa_d.strip().upper()
                else:
                    oa_here = ""
                if oa_here in oa_to_extra_init:
                    explicit_split_oa_periods.add(p_k)

    inferred_brma_slots: dict[str, set[int]] = {}
    if split_brma_by_hh or explicit_split_oa_periods:
        all_split_periods = sorted(
            {p for overrides in split_brma_by_hh.values() for p in overrides}
            | explicit_split_oa_periods
            | {
                p
                for hh_i, overrides in split_brma_by_hh.items()
                for p in explicit_brma_by_hh.get(hh_i, {})
                if p != "__scalar__"
                and any(op != "__scalar__" and op < p for op in overrides)
            }
        )
        year_split_periods = [p for p in all_split_periods if p != "__scalar__"]

        def _oa_for_period(oa_val: Any, p_str: str) -> str:
            if isinstance(oa_val, dict) and oa_val:
                norm = {
                    (_period_to_year_str(k) or str(k)): str(v)
                    for k, v in oa_val.items()
                }
                if p_str in norm:
                    return norm[p_str]
                if p_str != "__scalar__":
                    prior = [k for k in sorted(norm) if k <= p_str]
                    if prior:
                        return norm[prior[-1]]
                return norm[sorted(norm)[0]]
            if isinstance(oa_val, str) and oa_val.strip():
                return oa_val.strip()
            return default_uk_oa_code()

        for hh_idx, hh_data in enumerate(households.values()):
            if not isinstance(hh_data, dict) or hh_idx in axis_targeted_hh_indices:
                continue
            hh_overrides = split_brma_by_hh.get(hh_idx, {})
            hh_explicit = explicit_brma_by_hh.get(hh_idx, {})
            if not year_split_periods:
                override = hh_overrides.get("__scalar__")
                if override is not None:
                    hh_data["brma"] = override
                else:
                    oa = _oa_for_period(hh_data.get("oa_code"), "__scalar__")
                    hh_data["brma"] = str(lookup_oas(np.array([oa], dtype=str)).brma[0])
            else:
                oa_val = hh_data.get("oa_code")
                norm_oas = (
                    {
                        (_period_to_year_str(k) or str(k)): str(v)
                        for k, v in oa_val.items()
                    }
                    if isinstance(oa_val, dict)
                    else {}
                )
                brma_map: dict[str, str] = {}
                for y in year_split_periods:
                    explicit_at_y = (
                        hh_explicit.get(y)
                        or hh_overrides.get(y)
                        or hh_overrides.get("__scalar__")
                    )
                    override = explicit_at_y
                    if override is None and hh_overrides:
                        prior_ys = [
                            py
                            for py in sorted(hh_overrides)
                            if py != "__scalar__" and py < y
                        ]
                        if prior_ys:
                            py = prior_ys[-1]
                            has_intervening_explicit = any(
                                ey != "__scalar__" and py < ey <= y
                                for ey in hh_explicit
                            )
                            oa_at_y = _oa_for_period(oa_val, y)
                            oa_at_py = _oa_for_period(oa_val, py)
                            if (
                                not has_intervening_explicit
                                and oa_at_y == oa_at_py
                                and all(
                                    norm_oas[k] == oa_at_y
                                    for k in norm_oas
                                    if py <= k <= y
                                )
                            ):
                                override = hh_overrides[py]
                    if override is not None:
                        brma_map[y] = override
                    else:
                        oa = _oa_for_period(oa_val, y)
                        brma_map[y] = str(lookup_oas(np.array([oa], dtype=str)).brma[0])
                    if explicit_at_y is None:
                        inferred_brma_slots.setdefault(y, set()).add(hh_idx)
                hh_data["brma"] = brma_map

    situation._inferred_geo_slots = {
        y: set(idxs) for y, idxs in inferred_carry_slots.items()
    }
    situation._inferred_brma_slots = {
        y: set(idxs) for y, idxs in inferred_brma_slots.items()
    }
    situation._dataset_year_geo_constraints = {
        y: {i: dict(c) for i, c in row_map.items()}
        for y, row_map in year_geo_constraints.items()
    }
    if inferred_slots_out is not None:
        inferred_slots_out.clear()
        for y, idxs in inferred_carry_slots.items():
            inferred_slots_out[y] = set(idxs)
    if inferred_brma_slots_out is not None:
        inferred_brma_slots_out.clear()
        for y, idxs in inferred_brma_slots.items():
            inferred_brma_slots_out[y] = set(idxs)
    if year_geo_constraints_out is not None:
        year_geo_constraints_out.clear()
        for y, row_map in year_geo_constraints.items():
            year_geo_constraints_out[y] = {i: dict(c) for i, c in row_map.items()}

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


def _patch_uk_derived_columns_for_rows(
    simulation,
    period,
    year_str: str,
    oa_strs: list[str],
    matched_mask: np.ndarray,
    *,
    super_set_input,
    vars_to_patch: list[str] | None = None,
    input_keys: set | None = None,
    visible_branches: set[str] | None = None,
    split_brma_overrides: dict[int, str] | None = None,
) -> None:
    """Patch ``matched_mask`` rows in any loaded derived UK geography columns."""
    from microcosm.geo.countries.uk import UK_LEGACY_LOCAL_AUTHORITY_ABOLITION_YEAR

    branch = simulation.branch_name
    oa_attrs = lookup_oas(np.array(oa_strs, dtype=str))
    year_int = int(year_str) if year_str.isdigit() else 2025
    derived_attr_map = {
        "region": "region",
        "region_code": "region_code",
        "country": "country",
        "local_authority": "local_authority",
        "local_authority_code": "local_authority_code",
        "brma": "brma",
        "constituency_code": "constituency_code",
        "lsoa_code": "lsoa_code",
        "msoa_code": "msoa_code",
        "ward_code": "ward_code",
        "itl3_code": "itl3_code",
        "itl2_code": "itl2_code",
        "itl1_code": "itl1_code",
    }
    target_vars = (
        vars_to_patch if vars_to_patch is not None else list(derived_attr_map.keys())
    )
    for var_name in target_vars:
        attr_name = derived_attr_map.get(var_name)
        if attr_name is None:
            continue
        if var_name not in simulation.tax_benefit_system.variables:
            continue
        if (
            vars_to_patch is None
            and input_keys is not None
            and visible_branches is not None
            and not any((var_name, kb, period) in input_keys for kb in visible_branches)
        ):
            continue
        holder = simulation.get_holder(var_name)
        existing = holder.get_array(period, branch)
        if existing is None:
            continue
        var_obj = holder.variable
        oa_col = getattr(oa_attrs, attr_name)
        if var_name == "brma" and split_brma_overrides:
            brma_patched = oa_col.tolist()
            for r_idx, override_brma in split_brma_overrides.items():
                if 0 <= r_idx < len(brma_patched):
                    brma_patched[r_idx] = override_brma
            oa_col = np.array(brma_patched, dtype=object)
        if (
            var_name == "local_authority"
            and oa_attrs.legacy_local_authority is not None
        ):
            valid_members = var_obj.possible_values._member_map_
            oa_col = np.array(
                [
                    leg
                    if (
                        leg
                        and year_int
                        < UK_LEGACY_LOCAL_AUTHORITY_ABOLITION_YEAR.get(leg, 2023)
                        and leg in valid_members
                    )
                    else cur
                    for cur, leg in zip(
                        oa_col.tolist(),
                        oa_attrs.legacy_local_authority.tolist(),
                    )
                ],
                dtype=object,
            )
        elif (
            var_name == "local_authority_code"
            and oa_attrs.legacy_local_authority_code is not None
            and oa_attrs.legacy_local_authority is not None
        ):
            oa_col = np.array(
                [
                    leg_cd
                    if (
                        leg_cd
                        and year_int
                        < UK_LEGACY_LOCAL_AUTHORITY_ABOLITION_YEAR.get(leg_nm, 2023)
                    )
                    else cur_cd
                    for cur_cd, leg_cd, leg_nm in zip(
                        oa_col.tolist(),
                        oa_attrs.legacy_local_authority_code.tolist(),
                        oa_attrs.legacy_local_authority.tolist(),
                    )
                ],
                dtype=str,
            )
        enum_cls = getattr(var_obj, "possible_values", None)
        if enum_cls is not None:
            legacy_names = enum_array_to_names(existing, enum_cls)
            patched = np.where(matched_mask, oa_col, legacy_names)
            super_set_input(var_name, year_str, enum_cls.encode(patched))
        else:
            legacy_str = np.array(
                [
                    v.decode("utf-8") if isinstance(v, bytes) else str(v)
                    for v in np.asarray(existing).tolist()
                ],
                dtype=str,
            )
            patched = np.where(matched_mask, oa_col, legacy_str)
            super_set_input(var_name, year_str, patched)


def resolve_simulation_geography(
    simulation,
    *,
    axis_targets_by_var_year: Mapping[tuple[str, str], set[int]] | None = None,
    axis_targets_any_year: Mapping[str, set[int]] | None = None,
    proto_hh_count: int | None = None,
    proto_supplied_var_years: Mapping[int, set[tuple[str, str]]] | None = None,
    default_period: Any = None,
    blank_flat_slots: set[tuple[str, str, int]] | None = None,
) -> None:
    """Resolve flat (build_from_variables) or axis-expanded UK geography inputs to oa_code."""
    if getattr(simulation, "built_from_dataset", False):
        return
    if getattr(simulation, "dataset", None) is not None and not getattr(
        simulation, "_from_situation", True
    ):
        return
    prev_syncing = getattr(simulation, "_syncing_geo_input", False)
    simulation._syncing_geo_input = True
    try:
        _resolve_simulation_geography_impl(
            simulation,
            axis_targets_by_var_year=axis_targets_by_var_year,
            axis_targets_any_year=axis_targets_any_year,
            proto_hh_count=proto_hh_count,
            proto_supplied_var_years=proto_supplied_var_years,
            default_period=default_period,
            blank_flat_slots=blank_flat_slots,
        )
    finally:
        simulation._syncing_geo_input = prev_syncing


def _resolve_simulation_geography_impl(
    simulation,
    *,
    axis_targets_by_var_year: Mapping[tuple[str, str], set[int]] | None = None,
    axis_targets_any_year: Mapping[str, set[int]] | None = None,
    proto_hh_count: int | None = None,
    proto_supplied_var_years: Mapping[int, set[tuple[str, str]]] | None = None,
    default_period: Any = None,
    blank_flat_slots: set[tuple[str, str, int]] | None = None,
) -> None:
    def _earliest_sim_year() -> str | None:
        years: list[str] = []
        for pop in simulation.populations.values():
            for h in pop._holders.values():
                for kp in h.get_known_periods():
                    cand = _period_to_year_str(kp)
                    if cand is not None:
                        years.append(cand)
        if years:
            return min(years)
        dp = (
            default_period
            if default_period is not None
            else getattr(simulation, "default_input_period", None)
        )
        return _period_to_year_str(dp) if dp is not None else None

    known_by_var: dict[str, list] = {}
    for var_name in UK_GEOGRAPHY_CONSTRAINT_VARIABLES:
        if var_name not in simulation.tax_benefit_system.variables:
            continue
        holder = simulation.get_holder(var_name)
        periods = list(holder.get_known_periods())
        if periods:
            known_by_var[var_name] = periods

    if not known_by_var:
        # Auto-created or unconstrained UK household with no geography inputs:
        # anchor at the earliest simulation year (e.g. 2024 if inputs are in
        # 2024) and mark it as inferred so later set_input edits carry through.
        y_str = _earliest_sim_year()
        if y_str is not None and simulation.household.count > 0:
            simulation.set_input(
                "oa_code",
                y_str,
                np.array(
                    [default_uk_oa_code()] * simulation.household.count, dtype=str
                ),
            )
            slots = dict(getattr(simulation, "_inferred_geo_slots", None) or {})
            slots.setdefault(y_str, set()).update(range(simulation.household.count))
            simulation._inferred_geo_slots = slots
        return

    if set(known_by_var) == {"oa_code"}:
        # Validate and canonicalize explicit oa_code inputs, fill blank "" cells
        # from prior-year carry or the default London OA (recording them as
        # inferred), and seed earliest_sim_year when all OAs are strictly later.
        holder = simulation.get_holder("oa_code")
        n_hh = simulation.household.count
        sorted_oa_periods = sorted(
            known_by_var["oa_code"], key=lambda kp: (kp.start, str(kp))
        )
        oa_years = [
            y for p in sorted_oa_periods if (y := _period_to_year_str(p)) is not None
        ]
        slots = dict(getattr(simulation, "_inferred_geo_slots", None) or {})
        prev_oa_by_row: list[str] = [""] * n_hh
        earliest_y = _earliest_sim_year()
        if (
            earliest_y is not None
            and oa_years
            and earliest_y < min(oa_years)
            and n_hh > 0
        ):
            default_oa = default_uk_oa_code()
            simulation.set_input(
                "oa_code",
                earliest_y,
                np.array([default_oa] * n_hh, dtype=str),
            )
            slots.setdefault(earliest_y, set()).update(range(n_hh))
            prev_oa_by_row = [default_oa] * n_hh
        for p in sorted_oa_periods:
            y_p = _period_to_year_str(p)
            arr = holder.get_array(p)
            if arr is None:
                continue
            raw_list = np.asarray(arr).tolist()
            normalized: list[str] = []
            changed = False
            for idx, raw in enumerate(raw_list):
                text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
                stripped = text.strip()
                if not _is_blank_uk_geo_value("oa_code", stripped):
                    canonical = resolve_oa_code({"oa_code": stripped}).anchor
                    normalized.append(canonical)
                    if idx < n_hh:
                        prev_oa_by_row[idx] = canonical
                    if canonical != text:
                        changed = True
                else:
                    fallback_oa = (
                        prev_oa_by_row[idx]
                        if idx < n_hh and prev_oa_by_row[idx]
                        else default_uk_oa_code()
                    )
                    normalized.append(fallback_oa)
                    if idx < n_hh:
                        prev_oa_by_row[idx] = fallback_oa
                    if y_p is not None:
                        slots.setdefault(y_p, set()).add(idx)
                    changed = True
            if changed:
                simulation.set_input("oa_code", p, np.array(normalized, dtype=str))
        simulation._inferred_geo_slots = slots
        return

    row_constraints_by_year: dict[str, list[dict[str, Any]]] = {}
    n_households = simulation.household.count
    has_axis_context = bool(axis_targets_by_var_year or axis_targets_any_year)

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
                if hasattr(arr, "possible_values"):
                    valid_enum_indices = {item.index for item in arr.possible_values}
                    for raw_idx in np.asarray(arr).tolist()[:n_households]:
                        if raw_idx not in valid_enum_indices:
                            raise GeographyConflictError(
                                f"Unknown {var_name} enum ordinal {raw_idx!r}."
                            )
                vals = arr.decode_to_str().tolist()
            else:
                vals = np.asarray(arr).tolist()
            rows = row_constraints_by_year.setdefault(
                y_str, [{} for _ in range(n_households)]
            )
            for idx in range(min(n_households, len(vals))):
                if blank_flat_slots and (var_name, y_str, idx) in blank_flat_slots:
                    continue
                if _is_blank_uk_geo_value(var_name, vals[idx]):
                    continue
                if has_axis_context and proto_hh_count:
                    proto_idx = idx % proto_hh_count
                    targeted = (
                        proto_idx
                        in (axis_targets_by_var_year or {}).get((var_name, y_str), ())
                    ) or (proto_idx in (axis_targets_any_year or {}).get(var_name, ()))
                    explicitly_supplied = proto_supplied_var_years is not None and (
                        var_name,
                        y_str,
                    ) in proto_supplied_var_years.get(proto_idx, ())
                    if not targeted and not explicitly_supplied:
                        if (
                            var_name in UK_REDUNDANT_DERIVED_INPUTS
                            or not str(vals[idx]).strip()
                        ):
                            continue
                if var_name in rows[idx] and _canonical_single_uk_constraint(
                    var_name, rows[idx][var_name]
                ) != _canonical_single_uk_constraint(var_name, vals[idx]):
                    raise GeographyConflictError(
                        f"Conflicting {var_name} values within year {y_str}: "
                        f"{rows[idx][var_name]!r} vs {vals[idx]!r}."
                    )
                rows[idx][var_name] = vals[idx]

    prev_oa_by_row: list[str | None] = [None] * n_households
    prev_split_brma_by_row: list[str | None] = [None] * n_households
    inferred_slots: dict[str, set[int]] = dict(
        getattr(simulation, "_inferred_geo_slots", None) or {}
    )
    inferred_brma_slots: dict[str, set[int]] = dict(
        getattr(simulation, "_inferred_brma_slots", None) or {}
    )
    dataset_year_geo_constraints: dict[str, dict[int, dict[str, Any]]] = {
        y: {i: dict(c) for i, c in row_map.items()}
        for y, row_map in (
            getattr(simulation, "_dataset_year_geo_constraints", None) or {}
        ).items()
    }

    # If all supplied geography (e.g. flat region={2026: "SCOTLAND"} or a 2026
    # geography axis) starts strictly after the simulation's earliest year (e.g.
    # 2025 rent/wages), seed the earliest year with the default London OA so
    # earlier-year calculations never see blank "" OA.
    earliest_y = _earliest_sim_year()
    if (
        earliest_y is not None
        and row_constraints_by_year
        and earliest_y < min(row_constraints_by_year)
        and n_households > 0
    ):
        default_oa = default_uk_oa_code()
        simulation.set_input(
            "oa_code",
            earliest_y,
            np.array([default_oa] * n_households, dtype=str),
        )
        inferred_slots.setdefault(earliest_y, set()).update(range(n_households))
        prev_oa_by_row = [default_oa] * n_households

    from microcosm.geo.countries.uk import _uk_split_brma_maps

    oa_to_extra_flat, _ = _uk_split_brma_maps(None)
    any_prior_split_brma = False
    for y_str in sorted(row_constraints_by_year):
        rows = row_constraints_by_year[y_str]
        resolved_oas: list[str] = []
        split_brmas: list[str | None] = [None] * len(rows)
        any_split_brma = False
        any_explicit_brma = False
        any_explicit_split_oa_brma = False
        for idx, row_dict in enumerate(rows):
            if not row_dict:
                oa = (
                    prev_oa_by_row[idx]
                    if prev_oa_by_row[idx] is not None
                    else default_uk_oa_code()
                )
                prev_oa_by_row[idx] = oa
                if prev_split_brma_by_row[idx] is not None:
                    split_brmas[idx] = prev_split_brma_by_row[idx]
                    any_split_brma = True
                inferred_slots.setdefault(y_str, set()).add(idx)
            else:
                prev_oa = prev_oa_by_row[idx]
                res = resolve_oa_code(row_dict)
                oa = res.anchor
                prev_oa_by_row[idx] = oa
                non_oa_row = {k: v for k, v in row_dict.items() if k != "oa_code"}
                if non_oa_row:
                    dataset_year_geo_constraints.setdefault(y_str, {})[idx] = dict(
                        non_oa_row
                    )
                if "brma" in row_dict:
                    any_explicit_brma = True
                    if oa.upper() in oa_to_extra_flat:
                        any_explicit_split_oa_brma = True
                    primary_brma = str(lookup_oas(np.array([oa], dtype=str)).brma[0])
                    chosen_brma = res.attributes.get("brma")
                    if chosen_brma and chosen_brma != primary_brma:
                        split_brmas[idx] = str(chosen_brma)
                        any_split_brma = True
                    prev_split_brma_by_row[idx] = split_brmas[idx]
                elif oa == prev_oa and prev_split_brma_by_row[idx] is not None:
                    split_brmas[idx] = prev_split_brma_by_row[idx]
                    any_split_brma = True
                else:
                    prev_split_brma_by_row[idx] = None
            resolved_oas.append(oa)
        simulation.set_input("oa_code", y_str, np.array(resolved_oas, dtype=str))
        write_brma = (
            any_split_brma
            or any_explicit_split_oa_brma
            or (any_prior_split_brma and any_explicit_brma)
        )
        if any_split_brma:
            any_prior_split_brma = True
        if write_brma and "brma" in simulation.tax_benefit_system.variables:
            primary_all = lookup_oas(np.array(resolved_oas, dtype=str)).brma.tolist()
            brma_vals = [
                sb if sb is not None else primary_all[i]
                for i, sb in enumerate(split_brmas)
            ]
            simulation.set_input("brma", y_str, brma_vals)
            for i, row_dict in enumerate(rows):
                if "brma" not in row_dict:
                    inferred_brma_slots.setdefault(y_str, set()).add(i)
        for var_name, periods in known_by_var.items():
            if var_name == "oa_code" or var_name not in UK_REDUNDANT_DERIVED_INPUTS:
                continue
            if var_name == "brma" and write_brma:
                continue
            holder = simulation.get_holder(var_name)
            for p in periods:
                if _period_to_year_str(p) == y_str:
                    _forget_input_key(simulation, holder, p, simulation.branch_name)

    simulation._inferred_geo_slots = inferred_slots
    simulation._inferred_brma_slots = inferred_brma_slots
    simulation._dataset_year_geo_constraints = dataset_year_geo_constraints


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
    value = normalize_nullable_uk_geo_input(variable_name, value)
    arr = np.asarray(value)
    if arr.ndim == 0:
        vals = [arr.item()] * n_hh
    else:
        vals = arr.tolist()
        if len(vals) != n_hh:
            raise ValueError(
                f"Expected {n_hh} value(s) for {variable_name}, got {len(vals)}."
            )

    # Scan periods <= p_obj per row, skipping blank "" entries so carried anchors
    # survive, while stopping at any move barrier so a prior OA is never
    # resurrected across an explicit legacy move.
    existing_oas: list[str] = [""] * n_hh
    blocked_oa_rows: set[int] = set()
    all_barrier_slots: dict[str, set[int]] = {}
    for slot_map in (
        getattr(simulation, "_geo_barrier_slots", None) or {},
        getattr(simulation, "_explicit_move_slots", None) or {},
    ):
        for y_k, idxs in slot_map.items():
            if idxs:
                all_barrier_slots.setdefault(y_k, set()).update(idxs)
    oa_holder = simulation.get_holder("oa_code")
    oa_candidates = sorted(
        (kp for kp in oa_holder.get_known_periods() if kp.start <= p_obj.start),
        key=lambda kp: kp.start,
        reverse=True,
    )
    for kp in oa_candidates:
        kp_y = _period_to_year_str(kp)
        kp_barriers = all_barrier_slots.get(kp_y, set()) if kp_y else set()
        oa_arr = oa_holder.get_array(kp, simulation.branch_name)
        if oa_arr is None:
            for idx in kp_barriers:
                if idx < n_hh and not existing_oas[idx]:
                    blocked_oa_rows.add(idx)
            continue
        row_strs = [
            (v.decode("utf-8") if isinstance(v, bytes) else str(v)).strip()
            for v in np.asarray(oa_arr).tolist()[:n_hh]
        ]
        for idx, s in enumerate(row_strs):
            if idx in blocked_oa_rows or existing_oas[idx]:
                continue
            if s:
                existing_oas[idx] = s
                continue
            if idx in kp_barriers:
                blocked_oa_rows.add(idx)
                continue
        if all(existing_oas[i] or i in blocked_oa_rows for i in range(n_hh)):
            break

    # Also track strictly earlier OAs (< p_obj.start) so setting oa_code="UNKNOWN"/""
    # at a later period carries forward the household's prior-year OA instead of London,
    # while stopping at any move barrier so a None/blank cell never crosses a barrier.
    prior_oas = [""] * n_hh
    blank_oa_geo_at_y = set(
        (getattr(simulation, "_blank_oa_with_geo_slots", None) or {}).get(y_str, set())
    )
    prior_blocked = set(blocked_oa_rows) | blank_oa_geo_at_y
    for kp in oa_candidates:
        if kp.start >= p_obj.start:
            continue
        kp_y = _period_to_year_str(kp)
        kp_barriers = all_barrier_slots.get(kp_y, set()) if kp_y else set()
        oa_arr = oa_holder.get_array(kp, simulation.branch_name)
        if oa_arr is None:
            for idx in kp_barriers:
                if idx < n_hh and not prior_oas[idx]:
                    prior_blocked.add(idx)
            continue
        row_strs = [
            (v.decode("utf-8") if isinstance(v, bytes) else str(v)).strip()
            for v in np.asarray(oa_arr).tolist()[:n_hh]
        ]
        for idx, s in enumerate(row_strs):
            if idx in prior_blocked or prior_oas[idx]:
                continue
            if not _is_blank_uk_geo_value("oa_code", s):
                prior_oas[idx] = s
                continue
            if idx in kp_barriers:
                prior_blocked.add(idx)
                continue
        if all(prior_oas[i] or i in prior_blocked for i in range(n_hh)):
            break

    visible_branches_now = set(simulation._get_visible_branch_names())
    visible_branch_list_pre = list(simulation._get_visible_branch_names())
    user_input_keys_now = getattr(simulation, "_user_input_keys", set())

    def _explicit_uk_pre_array(var_name: str, target_period):
        if var_name not in simulation.tax_benefit_system.variables:
            return None
        h = simulation.get_holder(var_name)
        h_is_inp = getattr(h, "_is_input", None)
        for vb in visible_branch_list_pre:
            cand = h._get_array_from_storage(target_period, vb)
            if cand is None:
                continue
            if (var_name, vb, target_period) in user_input_keys_now and (
                h_is_inp is None or h_is_inp(target_period, vb)
            ):
                return cand
            break
        return None

    # Preserve an existing valid secondary split-BRMA — or explicit primary BRMA
    # on a split-BRMA OA — on unchanged OAs when a non-BRMA geography edit (or a
    # blank None/"" cell in a BRMA vector edit) leaves the household on the same OA.
    from microcosm.geo.countries.uk import _uk_split_brma_maps

    oa_to_extra, _ = _uk_split_brma_maps(None)
    existing_split_brmas: list[str] = [""] * n_hh
    existing_explicit_split_oa_brma_at_p: set[int] = set()
    has_blank_brma_cell = variable_name == "brma" and any(
        _is_blank_uk_geo_value("brma", v) for v in vals
    )
    if (
        (variable_name != "brma" or has_blank_brma_cell)
        and "brma" in simulation.tax_benefit_system.variables
        and any(existing_oas)
    ):
        from policyengine_uk.variables.household.demographic.locations import BRMAName

        if oa_to_extra:
            brma_holder = simulation.get_holder("brma")
            brma_inferred_slots = (
                getattr(simulation, "_inferred_brma_slots", None) or {}
            )
            # Check explicit non-inferred BRMA at p_obj itself on split-BRMA OAs
            # (including explicit primary BRMAs like LOUGH_NEAGH_UPPER on N20000795).
            b_arr_p = _explicit_uk_pre_array("brma", p_obj)
            if b_arr_p is not None:
                b_inferred_p = brma_inferred_slots.get(y_str, set())
                for idx in range(n_hh):
                    if idx in b_inferred_p:
                        continue
                    cur_o = existing_oas[idx].upper()
                    if cur_o and cur_o in oa_to_extra:
                        existing_explicit_split_oa_brma_at_p.add(idx)

            brma_candidates = sorted(
                (
                    kp
                    for kp in brma_holder.get_known_periods()
                    if kp.start <= p_obj.start
                ),
                key=lambda kp: kp.start,
                reverse=True,
            )
            seen_brma_rows: set[int] = set()
            for bkp in brma_candidates:
                b_arr = _explicit_uk_pre_array("brma", bkp)
                if b_arr is None:
                    continue
                bkp_y = _period_to_year_str(bkp)
                bkp_inferred = brma_inferred_slots.get(bkp_y, set()) if bkp_y else set()
                b_names = enum_array_to_names(b_arr, BRMAName).tolist()
                # Check OA at bkp and any intervening oa_code periods in (bkp, p_obj]
                oas_at_or_after = []
                for kp in oa_candidates:
                    if bkp.start <= kp.start <= p_obj.start:
                        arr_kp = oa_holder.get_array(kp, simulation.branch_name)
                        if arr_kp is not None:
                            oas_at_or_after.append(
                                [
                                    (
                                        v.decode("utf-8")
                                        if isinstance(v, bytes)
                                        else str(v)
                                    ).strip()
                                    for v in np.asarray(arr_kp).tolist()[:n_hh]
                                ]
                            )
                for idx in range(min(n_hh, len(b_names))):
                    if idx in seen_brma_rows or idx in bkp_inferred:
                        continue
                    seen_brma_rows.add(idx)
                    cur_o = existing_oas[idx].upper()
                    if not cur_o or existing_split_brmas[idx]:
                        continue
                    b_val = str(b_names[idx])
                    if b_val not in oa_to_extra.get(cur_o, ()):
                        continue
                    if all(
                        (not row_s[idx] or row_s[idx].upper() == cur_o)
                        for row_s in oas_at_or_after
                        if idx < len(row_s)
                    ):
                        existing_split_brmas[idx] = b_val
                if len(seen_brma_rows) >= n_hh:
                    break

    # For unanchored rows (not existing_oas[idx]), collect existing explicit
    # legacy UK geography constraints (both coarse & fine), separating
    # current-year inputs (kp == p_obj) from older prior-year inputs (kp < p_obj)
    # so current-year inputs are intersected FIRST and stale prior-year inputs
    # (e.g. 2025 CITY_OF_LONDON vs 2026 SCOTLAND + GREATER_GLASGOW) never drop
    # compatible current-year geography. Also collect when variable_name == "oa_code"
    # so reapplying oa_code="UNKNOWN"/"" on an unanchored legacy household
    # keeps it unanchored instead of relocating it to Central London.
    existing_legacy_current_by_row: list[dict[str, Any]] = [{} for _ in range(n_hh)]
    existing_legacy_prior_by_row: list[list[tuple[Any, str, Any]]] = [
        [] for _ in range(n_hh)
    ]
    if any(not o for o in existing_oas):
        _UK_ALL_LEGACY_VARS = (
            "ward_code",
            "lsoa_code",
            "msoa_code",
            "constituency_code",
            "constituency_code_oa",
            "local_authority",
            "local_authority_code",
            "la_code_oa",
            "brma",
            "itl3_code",
            "itl2_code",
            "itl1_code",
            "region",
            "region_code",
            "country",
        )
        enum_classes_pre = _uk_enum_classes()
        for geo_v in _UK_ALL_LEGACY_VARS:
            if (
                geo_v == variable_name
                or geo_v not in simulation.tax_benefit_system.variables
            ):
                continue
            g_holder = simulation.get_holder(geo_v)
            seen_prior_var: set[int] = set()
            for kp in sorted(
                (kp for kp in g_holder.get_known_periods() if kp.start <= p_obj.start),
                key=lambda kp: kp.start,
                reverse=True,
            ):
                g_arr = _explicit_uk_pre_array(geo_v, kp)
                if g_arr is None:
                    continue
                if geo_v in enum_classes_pre:
                    g_vals = enum_array_to_names(
                        g_arr, enum_classes_pre[geo_v]
                    ).tolist()
                elif hasattr(g_arr, "decode_to_str"):
                    g_vals = g_arr.decode_to_str().tolist()
                else:
                    g_vals = np.asarray(g_arr).tolist()
                is_cur_period = kp.start == p_obj.start
                for idx in range(min(n_hh, len(g_vals))):
                    if existing_oas[idx]:
                        continue
                    val_r = g_vals[idx]
                    if _is_blank_uk_geo_value(geo_v, val_r):
                        continue
                    if is_cur_period:
                        if geo_v not in existing_legacy_current_by_row[idx]:
                            existing_legacy_current_by_row[idx][geo_v] = val_r
                    elif (
                        geo_v not in existing_legacy_current_by_row[idx]
                        and idx not in seen_prior_var
                    ):
                        existing_legacy_prior_by_row[idx].append(
                            (kp.start, geo_v, val_r)
                        )
                        seen_prior_var.add(idx)
                if all(
                    existing_oas[i]
                    or geo_v in existing_legacy_current_by_row[i]
                    or i in seen_prior_var
                    for i in range(n_hh)
                ):
                    break
        for idx in range(n_hh):
            if existing_legacy_prior_by_row[idx]:
                existing_legacy_prior_by_row[idx].sort(
                    key=lambda item: item[0], reverse=True
                )

    prev_inferred_geo_y = set(
        (getattr(simulation, "_inferred_geo_slots", None) or {}).get(y_str, set())
    )
    prev_inferred_brma_y = set(
        (getattr(simulation, "_inferred_brma_slots", None) or {}).get(y_str, set())
    )
    has_explicit_oa_at_p = any(
        ("oa_code", kb, p_obj) in user_input_keys_now for kb in visible_branches_now
    )
    resolved_oas: list[str] = []
    inferred_indices: set[int] = set()
    inferred_brma_indices: set[int] = set()
    edited_indices: set[int] = set()
    preserved_explicit_brma_rows: set[int] = set()
    split_brma_overrides: dict[int, str] = {}
    explicit_non_oa_updates: dict[int, tuple[str, str, bool]] = {}
    cleared_non_oa_indices: set[int] = set()

    def _norm_uk_geo_constraint_str(var_n: str, raw_v: Any) -> str:
        enum_c = _uk_enum_classes().get(var_n)
        if hasattr(raw_v, "name"):
            return str(raw_v.name).strip()
        if isinstance(raw_v, (int, np.integer)) and not isinstance(raw_v, bool):
            if enum_c is not None:
                names = enum_c._member_names_
                idx_i = int(raw_v)
                if 0 <= idx_i < len(names):
                    return str(names[idx_i]).strip()
        raw_s = (
            raw_v.decode("utf-8").strip()
            if isinstance(raw_v, bytes)
            else str(raw_v).strip()
        )
        if enum_c is not None and raw_s:
            if raw_s in enum_c._member_map_:
                return raw_s
            upper_tok = raw_s.upper().replace(" ", "_").replace("-", "_")
            if upper_tok in enum_c._member_map_:
                return upper_tok
            for member in enum_c:
                if str(member.value).strip().upper() == raw_s.upper():
                    return str(member.name)
            try:
                attr_v = resolve_oa_code({var_n: raw_s}).attributes.get(var_n)
                if attr_v and str(attr_v) in enum_c._member_map_:
                    return str(attr_v)
            except GeographyConflictError:
                pass
        return raw_s

    for idx, v in enumerate(vals):
        cur_oa = existing_oas[idx] if idx < len(existing_oas) else ""
        if v is not None:
            edited_indices.add(idx)
        if _is_blank_uk_geo_value(variable_name, v):
            if v is not None and variable_name != "oa_code":
                cleared_non_oa_indices.add(idx)
            if (v is None or variable_name != "oa_code") and cur_oa:
                resolved_oas.append(cur_oa)
                if idx in prev_inferred_geo_y or not has_explicit_oa_at_p:
                    inferred_indices.add(idx)
                is_untouched_explicit_split_primary = (
                    v is None and idx in existing_explicit_split_oa_brma_at_p
                )
                if existing_split_brmas[idx] and (v is None or variable_name != "brma"):
                    split_brma_overrides[idx] = existing_split_brmas[idx]
                elif (
                    variable_name == "brma" and not is_untouched_explicit_split_primary
                ):
                    inferred_brma_indices.add(idx)
                if is_untouched_explicit_split_primary or (
                    variable_name != "brma"
                    and idx in existing_explicit_split_oa_brma_at_p
                ):
                    preserved_explicit_brma_rows.add(idx)
                if (
                    variable_name == "brma"
                    and idx in prev_inferred_brma_y
                    and not is_untouched_explicit_split_primary
                ):
                    inferred_brma_indices.add(idx)
            else:
                carried_oa = prior_oas[idx] if idx < len(prior_oas) else ""
                if carried_oa and variable_name == "oa_code":
                    req_c_clear = (
                        (
                            getattr(simulation, "_dataset_year_geo_constraints", None)
                            or {}
                        )
                        .get(y_str, {})
                        .get(idx)
                    )
                    if req_c_clear:
                        try:
                            resolve_oa_code({"oa_code": carried_oa, **req_c_clear})
                        except GeographyConflictError:
                            carried_oa = ""
                if (
                    not carried_oa
                    and cur_oa
                    and variable_name == "oa_code"
                    and isinstance(v, (str, bytes))
                    and (v.decode("utf-8") if isinstance(v, bytes) else v)
                    .strip()
                    .upper()
                    in ("", "UNKNOWN")
                ):
                    carried_oa = cur_oa
                has_unanchored_legacy = not cur_oa and bool(
                    existing_legacy_current_by_row[idx]
                    or existing_legacy_prior_by_row[idx]
                )
                if not carried_oa and (
                    v is None or (variable_name == "oa_code" and has_unanchored_legacy)
                ):
                    # Preserve an untouched unanchored legacy household row (or
                    # an unanchored legacy household whose oa_code is set to
                    # blank/"UNKNOWN") as unanchored ("") so its legacy
                    # region/BRMA/etc. inputs stay exact instead of relocating
                    # to Central London.
                    resolved_oas.append("")
                    inferred_indices.add(idx)
                    continue
                final_oa = carried_oa or default_uk_oa_code()
                resolved_oas.append(final_oa)
                if existing_split_brmas[idx] and final_oa.upper() == cur_oa.upper():
                    split_brma_overrides[idx] = existing_split_brmas[idx]
                elif variable_name == "brma":
                    inferred_brma_indices.add(idx)
                inferred_indices.add(idx)
            continue
        if variable_name != "oa_code" and cur_oa:
            try:
                res = resolve_oa_code({"oa_code": cur_oa, variable_name: v})
                resolved_oas.append(res.anchor)
                explicit_non_oa_updates[idx] = (
                    variable_name,
                    _norm_uk_geo_constraint_str(variable_name, v),
                    res.anchor.upper() == cur_oa.upper(),
                )
                if variable_name == "brma":
                    primary_brma = str(
                        lookup_oas(np.array([res.anchor], dtype=str)).brma[0]
                    )
                    chosen_brma = res.attributes.get("brma")
                    if chosen_brma and chosen_brma != primary_brma:
                        split_brma_overrides[idx] = str(chosen_brma)
                    if res.anchor.upper() in oa_to_extra:
                        preserved_explicit_brma_rows.add(idx)
                else:
                    if (
                        existing_split_brmas[idx]
                        and res.anchor.upper() == cur_oa.upper()
                    ):
                        split_brma_overrides[idx] = existing_split_brmas[idx]
                    if (
                        idx in existing_explicit_split_oa_brma_at_p
                        and res.anchor.upper() == cur_oa.upper()
                    ):
                        preserved_explicit_brma_rows.add(idx)
                continue
            except GeographyConflictError:
                pass
        if (
            variable_name != "oa_code"
            and not cur_oa
            and (
                existing_legacy_current_by_row[idx] or existing_legacy_prior_by_row[idx]
            )
        ):
            acc: dict[str, Any] = {variable_name: v}
            best_res = None
            cur_leg = existing_legacy_current_by_row[idx]
            if cur_leg:
                try:
                    best_res = resolve_oa_code({**cur_leg, variable_name: v})
                    acc = {**cur_leg, variable_name: v}
                except GeographyConflictError:
                    for lk, lv in cur_leg.items():
                        try:
                            cand_res = resolve_oa_code({**acc, lk: lv})
                            acc[lk] = lv
                            best_res = cand_res
                        except GeographyConflictError:
                            continue
            for _, lk, lv in existing_legacy_prior_by_row[idx]:
                if lk in acc:
                    continue
                try:
                    cand_res = resolve_oa_code({**acc, lk: lv})
                    acc[lk] = lv
                    best_res = cand_res
                except GeographyConflictError:
                    continue
            if best_res is not None:
                resolved_oas.append(best_res.anchor)
                explicit_non_oa_updates[idx] = (
                    variable_name,
                    _norm_uk_geo_constraint_str(variable_name, v),
                    False,
                )
                if "brma" in acc:
                    primary_brma = str(
                        lookup_oas(np.array([best_res.anchor], dtype=str)).brma[0]
                    )
                    chosen_brma = best_res.attributes.get("brma")
                    if chosen_brma and chosen_brma != primary_brma:
                        split_brma_overrides[idx] = str(chosen_brma)
                    if (
                        variable_name == "brma"
                        and best_res.anchor.upper() in oa_to_extra
                    ):
                        preserved_explicit_brma_rows.add(idx)
                continue
        from policyengine_uk.utils.data_source import built_from_data

        is_dataset_sim = built_from_data(simulation)
        _coarse_uk_vars = frozenset(
            {"region", "region_code", "region_code_oa", "itl1_code", "country"}
        )
        res = resolve_oa_code({variable_name: v})
        if is_dataset_sim and variable_name in _coarse_uk_vars:
            from policyengine_uk.variables.household.BRMA import REGION_DEFAULT_BRMA
            from policyengine_uk.variables.household.demographic.geography import Region

            if (
                variable_name == "country"
                and str(v.name if hasattr(v, "name") else v).strip().upper()
                == "ENGLAND"
            ):
                target_reg = Region.LONDON.name
            else:
                target_reg = str(res.attributes.get("region", "") or "")
            def_brma = (
                REGION_DEFAULT_BRMA.get(Region[target_reg])
                if target_reg in Region._member_map_
                else None
            )
            if def_brma is not None:
                res = resolve_oa_code(
                    {variable_name: v, "region": target_reg, "brma": def_brma.name}
                )
        resolved_oas.append(res.anchor)
        if variable_name != "oa_code":
            explicit_non_oa_updates[idx] = (
                variable_name,
                _norm_uk_geo_constraint_str(variable_name, v),
                bool(cur_oa and res.anchor.upper() == cur_oa.upper()),
            )
        if variable_name == "brma" and res.anchor.upper() in oa_to_extra:
            preserved_explicit_brma_rows.add(idx)
        if (
            variable_name == "oa_code"
            and existing_split_brmas[idx]
            and res.anchor.upper() == cur_oa.upper()
        ):
            split_brma_overrides[idx] = existing_split_brmas[idx]
        if (
            variable_name == "oa_code"
            and idx in existing_explicit_split_oa_brma_at_p
            and res.anchor.upper() == cur_oa.upper()
        ):
            preserved_explicit_brma_rows.add(idx)

    pre_edit_brmas: list[str] | None = None
    if (
        (
            split_brma_overrides
            or preserved_explicit_brma_rows
            or variable_name == "brma"
        )
        and any(not o for o in resolved_oas)
        and "brma" in simulation.tax_benefit_system.variables
    ):
        brma_raw_pre = simulation.calculate("brma", y_str, decode_enums=True)
        pre_edit_brmas = [
            (v.decode("utf-8") if isinstance(v, bytes) else str(v)).strip()
            for v in np.asarray(brma_raw_pre).tolist()[:n_hh]
        ]

    return {
        "variable_name": variable_name,
        "year_str": y_str,
        "period": p_obj,
        "resolved_oas": resolved_oas,
        "inferred_indices": inferred_indices,
        "inferred_brma_indices": inferred_brma_indices,
        "edited_indices": edited_indices,
        "preserved_explicit_brma_rows": preserved_explicit_brma_rows,
        "split_brma_overrides": split_brma_overrides,
        "pre_edit_brmas": pre_edit_brmas,
        "explicit_non_oa_updates": explicit_non_oa_updates,
        "cleared_non_oa_indices": cleared_non_oa_indices,
    }


def apply_post_init_geography_input(
    simulation,
    super_set_input,
    prepared: dict[str, Any] | None,
) -> None:
    """Apply resolved ``oa_code``, propagate into inferred future carry slots,
    and invalidate stale calculated caches >= period on the current branch.
    """
    if prepared is None:
        return
    from policyengine_core import periods as pe_periods
    from policyengine_core.periods import ETERNITY

    y_str = prepared["year_str"]
    p_obj = prepared["period"]
    resolved_oas: list[str] = prepared["resolved_oas"]
    branch = simulation.branch_name
    visible_branches = set(simulation._get_visible_branch_names())
    ancestor_branches = visible_branches - {branch}
    n_hh = len(resolved_oas)

    simulation._syncing_geo_input = True
    try:
        super_set_input("oa_code", y_str, np.array(resolved_oas, dtype=str))
        if (
            getattr(simulation, "input_variables", None) is not None
            and "oa_code" not in simulation.input_variables
        ):
            simulation.input_variables = list(simulation.input_variables) + ["oa_code"]
        matched_oas = np.array([bool(o) for o in resolved_oas], dtype=bool)
        split_brma_overrides: dict[int, str] = (
            prepared.get("split_brma_overrides") or {}
        )
        preserved_explicit_brma_rows: set[int] = set(
            prepared.get("preserved_explicit_brma_rows") or ()
        )
        cur_input_keys = getattr(simulation, "_user_input_keys", set())
        wrote_brma = False
        shadow_vars: list[str] = []
        if not matched_oas.all():
            # Preserve untouched unanchored legacy rows (oa_code == "") by
            # patching only anchored rows in any stored derived columns.
            _patch_uk_derived_columns_for_rows(
                simulation,
                p_obj,
                y_str,
                resolved_oas,
                matched_oas,
                super_set_input=super_set_input,
                input_keys=cur_input_keys,
                visible_branches=visible_branches,
                split_brma_overrides=split_brma_overrides,
            )
            # If a split-OA BRMA override was applied — or a BRMA edit restores
            # the primary BRMA over a prior-year BRMA — when no stored brma
            # column existed at p_obj yet, write brma with overrides/primary
            # for anchored rows and each untouched unanchored row's pre-edit BRMA.
            if "brma" in simulation.tax_benefit_system.variables:
                brma_h = simulation.get_holder("brma")
                has_prior_brma_mix = any(
                    kp.start < p_obj.start and brma_h.get_array(kp, branch) is not None
                    for kp in brma_h.get_known_periods()
                )
                has_brma_input_now = brma_h.get_array(
                    p_obj, branch
                ) is not None and any(
                    ("brma", kb, p_obj) in cur_input_keys for kb in visible_branches
                )
                if not has_brma_input_now and (
                    split_brma_overrides
                    or preserved_explicit_brma_rows
                    or (has_prior_brma_mix and prepared.get("variable_name") == "brma")
                ):
                    primary_all = lookup_oas(
                        np.array(resolved_oas, dtype=str)
                    ).brma.tolist()
                    pre_edit_brmas: list[str] = prepared.get("pre_edit_brmas") or []
                    brma_vals = [
                        (
                            split_brma_overrides.get(i, primary_all[i])
                            if matched_oas[i]
                            else (
                                pre_edit_brmas[i]
                                if i < len(pre_edit_brmas) and pre_edit_brmas[i]
                                else "MAIDSTONE"
                            )
                        )
                        for i in range(n_hh)
                    ]
                    super_set_input("brma", y_str, brma_vals)
                    wrote_brma = True
                    shadow_vars.append("brma")
        else:
            if "brma" in simulation.tax_benefit_system.variables:
                brma_h = simulation.get_holder("brma")
                has_prior_brma = any(
                    kp.start < p_obj.start and brma_h.get_array(kp, branch) is not None
                    for kp in brma_h.get_known_periods()
                )
                has_current_brma_input = brma_h.get_array(
                    p_obj, branch
                ) is not None and any(
                    ("brma", kb, p_obj) in cur_input_keys for kb in visible_branches
                )
                if (
                    split_brma_overrides
                    or preserved_explicit_brma_rows
                    or (
                        has_prior_brma
                        and (
                            prepared.get("variable_name") == "brma"
                            or has_current_brma_input
                        )
                    )
                ):
                    primary_all = lookup_oas(
                        np.array(resolved_oas, dtype=str)
                    ).brma.tolist()
                    brma_vals = [
                        split_brma_overrides.get(i, primary_all[i]) for i in range(n_hh)
                    ]
                    super_set_input("brma", y_str, brma_vals)
                    wrote_brma = True
            shadow_vars: list[str] = []
            for var_to_clear in UK_REDUNDANT_DERIVED_INPUTS:
                if var_to_clear not in simulation.tax_benefit_system.variables:
                    continue
                if var_to_clear == "brma" and wrote_brma:
                    continue
                holder = simulation.get_holder(var_to_clear)
                _forget_input_key(simulation, holder, p_obj, branch)
                if ancestor_branches and any(
                    holder._get_array_from_storage(p_obj, ab) is not None
                    for ab in ancestor_branches
                ):
                    shadow_vars.append(var_to_clear)
            if shadow_vars:
                _patch_uk_derived_columns_for_rows(
                    simulation,
                    p_obj,
                    y_str,
                    resolved_oas,
                    np.ones(n_hh, dtype=bool),
                    super_set_input=super_set_input,
                    vars_to_patch=shadow_vars,
                )

        # Propagate edited rows into future years whose anchors were inferred
        # by carry-forward or left blank "" while another household supplied
        # that year, stopping at any explicit non-empty oa_code INPUT, move
        # barrier, or conflicting future legacy geography INPUT (never stopping
        # on a calculated cache!).
        input_keys_now = {
            k
            for k in getattr(simulation, "_user_input_keys", set())
            if k[1] in visible_branches
        }
        visible_branch_list = list(simulation._get_visible_branch_names())

        def _explicit_uk_input_array(var_name: str, target_period):
            if var_name not in simulation.tax_benefit_system.variables:
                return None
            h = simulation.get_holder(var_name)
            h_is_inp = getattr(h, "_is_input", None)
            for vb in visible_branch_list:
                cand = h._get_array_from_storage(target_period, vb)
                if cand is None:
                    continue
                if (var_name, vb, target_period) in input_keys_now and (
                    h_is_inp is None or h_is_inp(target_period, vb)
                ):
                    return cand
                break
            return None

        raw_slots = getattr(simulation, "_inferred_geo_slots", None) or {}
        inferred_slots = {k: set(v) for k, v in raw_slots.items()}
        raw_barriers = getattr(simulation, "_geo_barrier_slots", None) or {}
        barrier_slots = {k: set(v) for k, v in raw_barriers.items()}
        raw_explicit_moves = getattr(simulation, "_explicit_move_slots", None) or {}
        explicit_move_slots = {k: set(v) for k, v in raw_explicit_moves.items()}
        edited_indices: set[int] = set(
            prepared.get("edited_indices")
            if prepared.get("edited_indices") is not None
            else range(n_hh)
        )
        raw_inferred_indices = set(prepared.get("inferred_indices") or ())
        anchored_edited_indices = {
            i
            for i in edited_indices
            if i not in raw_inferred_indices
            and i < len(resolved_oas)
            and bool(resolved_oas[i])
        }
        if y_str in barrier_slots:
            remaining_barriers_y = barrier_slots[y_str] - anchored_edited_indices
            if remaining_barriers_y:
                barrier_slots[y_str] = remaining_barriers_y
            else:
                barrier_slots.pop(y_str, None)
        if y_str in explicit_move_slots:
            remaining_moves_y = explicit_move_slots[y_str] - anchored_edited_indices
            if remaining_moves_y:
                explicit_move_slots[y_str] = remaining_moves_y
            else:
                explicit_move_slots.pop(y_str, None)
        protected_unanchored_y = barrier_slots.get(
            y_str, set()
        ) | explicit_move_slots.get(y_str, set())
        blank_oa_y_now = (
            getattr(simulation, "_blank_oa_with_geo_slots", None) or {}
        ).get(y_str, set())
        inferred_indices: set[int] = {
            i
            for i in raw_inferred_indices
            if (i not in protected_unanchored_y or bool(resolved_oas[i]))
            and not (i in blank_oa_y_now and i in explicit_move_slots.get(y_str, set()))
        }
        if inferred_indices:
            inferred_slots[y_str] = inferred_indices
        else:
            inferred_slots.pop(y_str, None)
        simulation._inferred_geo_slots = inferred_slots
        simulation._geo_barrier_slots = barrier_slots
        simulation._explicit_move_slots = explicit_move_slots
        if anchored_edited_indices:
            raw_blank_slots = (
                getattr(simulation, "_blank_oa_with_geo_slots", None) or {}
            )
            if y_str in raw_blank_slots:
                blank_slots = {k: set(v) for k, v in raw_blank_slots.items()}
                rem_blank = blank_slots[y_str] - anchored_edited_indices
                if rem_blank:
                    blank_slots[y_str] = rem_blank
                else:
                    blank_slots.pop(y_str, None)
                simulation._blank_oa_with_geo_slots = blank_slots
        raw_dc_slots = getattr(simulation, "_dataset_year_geo_constraints", None) or {}
        explicit_non_oa_updates_p: dict[int, tuple[str, str, bool]] = (
            prepared.get("explicit_non_oa_updates") or {}
        )
        cleared_non_oa_p: set[int] = set(prepared.get("cleared_non_oa_indices") or ())
        edit_var_name = prepared.get("variable_name")
        if (
            (anchored_edited_indices and y_str in raw_dc_slots)
            or explicit_non_oa_updates_p
            or (cleared_non_oa_p and y_str in raw_dc_slots)
        ):
            dc_slots = {
                k: {rk: dict(rv) for rk, rv in v.items()}
                for k, v in raw_dc_slots.items()
            }
            if edit_var_name == "oa_code":
                if y_str in dc_slots:
                    for idx in anchored_edited_indices:
                        prev_c_map = dc_slots[y_str].get(idx)
                        if not prev_c_map:
                            continue
                        new_oa_i = resolved_oas[idx] if idx < len(resolved_oas) else ""
                        if not new_oa_i:
                            dc_slots[y_str].pop(idx, None)
                            continue
                        kept_c_map: dict[str, Any] = {}
                        for ck, cv in prev_c_map.items():
                            try:
                                resolve_oa_code({"oa_code": new_oa_i, ck: cv})
                                kept_c_map[ck] = cv
                            except GeographyConflictError:
                                pass
                        if kept_c_map:
                            dc_slots[y_str][idx] = kept_c_map
                        else:
                            dc_slots[y_str].pop(idx, None)
            else:
                if y_str in dc_slots:
                    for idx in cleared_non_oa_p:
                        if idx in dc_slots[y_str]:
                            dc_slots[y_str][idx].pop(edit_var_name, None)
                            if not dc_slots[y_str][idx]:
                                dc_slots[y_str].pop(idx, None)
                    for idx in anchored_edited_indices:
                        if idx not in explicit_non_oa_updates_p:
                            dc_slots[y_str].pop(idx, None)
                for idx, (
                    c_var,
                    c_val,
                    kept_same_oa,
                ) in explicit_non_oa_updates_p.items():
                    if kept_same_oa:
                        dc_slots.setdefault(y_str, {}).setdefault(idx, {})[c_var] = (
                            c_val
                        )
                    else:
                        dc_slots.setdefault(y_str, {})[idx] = {c_var: c_val}
            if y_str in dc_slots and not dc_slots[y_str]:
                dc_slots.pop(y_str, None)
            simulation._dataset_year_geo_constraints = dc_slots
        raw_brma_slots = getattr(simulation, "_inferred_brma_slots", None) or {}
        inferred_brma_slots = {k: set(v) for k, v in raw_brma_slots.items()}
        inferred_brma_indices: set[int] = set(
            prepared.get("inferred_brma_indices") or ()
        )
        if prepared.get("variable_name") == "brma":
            if inferred_brma_indices:
                inferred_brma_slots[y_str] = set(inferred_brma_indices)
            else:
                inferred_brma_slots.pop(y_str, None)
        elif wrote_brma:
            # Non-BRMA edit materialized a brma array at y_str; keep explicit
            # split/primary BRMA rows non-inferred and mark the rest inferred.
            inferred_y_brma = {
                i
                for i in range(n_hh)
                if i not in split_brma_overrides
                and i not in preserved_explicit_brma_rows
            }
            if inferred_y_brma:
                inferred_brma_slots[y_str] = inferred_y_brma
            else:
                inferred_brma_slots.pop(y_str, None)
        simulation._inferred_brma_slots = inferred_brma_slots
        oa_holder = simulation.get_holder("oa_code")
        future_kp_sources = list(oa_holder.get_known_periods())
        for geo_v in UK_GEOGRAPHY_CONSTRAINT_VARIABLES:
            if geo_v != "oa_code" and geo_v in simulation.tax_benefit_system.variables:
                future_kp_sources.extend(
                    simulation.get_holder(geo_v).get_known_periods()
                )
        future_years = sorted(
            {
                _period_to_year_str(kp)
                for kp in future_kp_sources
                if kp.start > p_obj.start and _period_to_year_str(kp) is not None
            }
            | {fy for fy in inferred_slots if fy > y_str}
            | {fy for fy in barrier_slots if fy > y_str}
            | {fy for fy in explicit_move_slots if fy > y_str}
        )
        active_rows = {i for i in range(n_hh) if bool(resolved_oas[i])}
        active_split_overrides: dict[int, str] = dict(split_brma_overrides)
        for fy in future_years:
            if not active_rows:
                break
            fy_period = pe_periods.period(fy)
            inferred_in_fy = inferred_slots.get(fy, set())
            barrier_in_fy = barrier_slots.get(fy, set())
            explicit_move_in_fy = explicit_move_slots.get(fy, set())
            oa_fy_arr = _explicit_uk_input_array("oa_code", fy_period)
            is_oa_input = oa_fy_arr is not None
            if oa_fy_arr is not None:
                cur_fy_oas = [
                    (v.decode("utf-8") if isinstance(v, bytes) else str(v)).strip()
                    for v in np.asarray(oa_fy_arr).tolist()[:n_hh]
                ]
            else:
                cur_fy_oas = [""] * n_hh

            # Always inspect explicit future legacy UK geography inputs at fy
            # BEFORE carrying into any blank/inferred OA slot (even when another
            # household supplied an explicit oa_code in a mixed column!) so an
            # earlier edit never overwrites a future legacy move.
            legacy_fy_by_row: list[dict[str, Any]] = [{} for _ in range(n_hh)]
            enum_classes_fy = _uk_enum_classes()
            for geo_v in UK_GEOGRAPHY_CONSTRAINT_VARIABLES:
                if geo_v == "oa_code":
                    continue
                g_arr = _explicit_uk_input_array(geo_v, fy_period)
                if g_arr is None:
                    continue
                if geo_v in enum_classes_fy:
                    g_vals = enum_array_to_names(g_arr, enum_classes_fy[geo_v]).tolist()
                elif hasattr(g_arr, "decode_to_str"):
                    g_vals = g_arr.decode_to_str().tolist()
                else:
                    g_vals = np.asarray(g_arr).tolist()
                for i_r in active_rows:
                    if i_r >= len(g_vals):
                        continue
                    val_r = g_vals[i_r]
                    if not _is_blank_uk_geo_value(geo_v, val_r):
                        legacy_fy_by_row[i_r][geo_v] = val_r

            def _uk_row_has_conflicting_future_move(row_i: int) -> bool:
                if not legacy_fy_by_row[row_i]:
                    return False
                try:
                    resolve_oa_code(
                        {"oa_code": resolved_oas[row_i], **legacy_fy_by_row[row_i]}
                    )
                    return False
                except GeographyConflictError:
                    return True

            carry_rows: set[int] = set()
            mixed_newly_barred: set[int] = set()
            explicit_stopped_rows: set[int] = set()
            for idx in list(active_rows):
                if idx in barrier_in_fy or idx in explicit_move_in_fy:
                    active_rows.discard(idx)
                    explicit_stopped_rows.add(idx)
                    if (
                        is_oa_input
                        and oa_fy_arr is not None
                        and _is_blank_uk_geo_value("oa_code", cur_fy_oas[idx])
                    ):
                        mixed_newly_barred.add(idx)
                elif idx in inferred_in_fy:
                    req_c = (
                        (
                            getattr(simulation, "_dataset_year_geo_constraints", None)
                            or {}
                        )
                        .get(fy, {})
                        .get(idx)
                    )
                    if req_c and resolved_oas[idx]:
                        try:
                            resolve_oa_code({"oa_code": resolved_oas[idx], **req_c})
                            carry_rows.add(idx)
                        except GeographyConflictError:
                            active_rows.discard(idx)
                            # The retained OA at fy is now pinned against the
                            # conflicting earlier edit (e.g. 2025 Scotland vs
                            # retained 2026 E00000001 under region=LONDON), so
                            # stop treating it as blank/inferred on export.
                            if fy in inferred_slots and idx in inferred_slots[fy]:
                                rem_inf = set(inferred_slots[fy]) - {idx}
                                if rem_inf:
                                    inferred_slots[fy] = rem_inf
                                else:
                                    inferred_slots.pop(fy, None)
                                simulation._inferred_geo_slots = inferred_slots
                            raw_bo_fy = (
                                getattr(simulation, "_blank_oa_with_geo_slots", None)
                                or {}
                            )
                            if fy in raw_bo_fy and idx in raw_bo_fy[fy]:
                                bo_copy = {k: set(v) for k, v in raw_bo_fy.items()}
                                bo_copy[fy].discard(idx)
                                if not bo_copy[fy]:
                                    bo_copy.pop(fy, None)
                                simulation._blank_oa_with_geo_slots = bo_copy
                    else:
                        carry_rows.add(idx)
                elif (
                    is_oa_input
                    and oa_fy_arr is not None
                    and not _is_blank_uk_geo_value("oa_code", cur_fy_oas[idx])
                ):
                    if cur_fy_oas[idx].upper() == resolved_oas[idx].upper() and (
                        prepared.get("variable_name") == "brma"
                        or idx in active_split_overrides
                    ):
                        carry_rows.add(idx)
                    else:
                        active_rows.discard(idx)
                elif (
                    is_oa_input
                    and oa_fy_arr is not None
                    and _is_blank_uk_geo_value("oa_code", cur_fy_oas[idx])
                ):
                    if _uk_row_has_conflicting_future_move(idx):
                        active_rows.discard(idx)
                        mixed_newly_barred.add(idx)
                    else:
                        carry_rows.add(idx)
                        inferred_slots.setdefault(fy, set()).add(idx)
                # Otherwise fy only holds a calculated cache: keep carrying!

            if mixed_newly_barred:
                barrier_slots.setdefault(fy, set()).update(mixed_newly_barred)
                simulation._geo_barrier_slots = barrier_slots

            if not carry_rows:
                # If no oa_code input exists at fy, check explicit legacy UK
                # geography inputs (e.g. region='SCOTLAND' in a multi-year
                # dataset) so an earlier edit (e.g. 2025 Wales) erects a move
                # barrier "" at fy instead of carrying a Welsh OA into Scotland!
                if not is_oa_input:
                    newly_barred: set[int] = set(explicit_stopped_rows)
                    for i_r in list(active_rows):
                        if _uk_row_has_conflicting_future_move(i_r):
                            newly_barred.add(i_r)
                            active_rows.discard(i_r)
                    if newly_barred:
                        barrier_slots.setdefault(fy, set()).update(newly_barred)
                        barrier_oas = [
                            (resolved_oas[i] if i in active_rows else "")
                            for i in range(n_hh)
                        ]
                        super_set_input("oa_code", fy, np.array(barrier_oas, dtype=str))
                        for i in active_rows:
                            if barrier_oas[i]:
                                inferred_slots.setdefault(fy, set()).add(i)
                        simulation._geo_barrier_slots = barrier_slots
                        simulation._inferred_geo_slots = inferred_slots
                continue
            for idx in carry_rows:
                cur_fy_oas[idx] = resolved_oas[idx]
            super_set_input("oa_code", fy, np.array(cur_fy_oas, dtype=str))
            # Preserve any explicit future-year BRMA input (split or explicit
            # primary switch) on rows whose carried OA is still valid for it.
            fy_split_overrides: dict[int, str] = {
                idx: val
                for idx, val in active_split_overrides.items()
                if idx in carry_rows
            }
            preserve_fy_brma = False
            explicit_preserved_brma_rows: set[int] = set()
            if "brma" in simulation.tax_benefit_system.variables:
                brma_fy = _explicit_uk_input_array("brma", fy_period)
                if brma_fy is not None:
                    from microcosm.geo.countries.uk import _uk_split_brma_maps
                    from policyengine_uk.variables.household.demographic.locations import (
                        BRMAName,
                    )

                    oa_to_extra, _ = _uk_split_brma_maps(None)
                    primary_fy_check = lookup_oas(
                        np.array(cur_fy_oas, dtype=str)
                    ).brma.tolist()
                    fy_b_names = enum_array_to_names(brma_fy, BRMAName).tolist()
                    inferred_brma_in_fy = inferred_brma_slots.get(fy, set())
                    for idx in carry_rows:
                        if idx in inferred_brma_in_fy:
                            continue
                        if idx >= len(fy_b_names):
                            continue
                        b_str = str(fy_b_names[idx])
                        oa_key = cur_fy_oas[idx].strip().upper()
                        if b_str in oa_to_extra.get(oa_key, ()):
                            fy_split_overrides[idx] = b_str
                            active_split_overrides[idx] = b_str
                            explicit_preserved_brma_rows.add(idx)
                        elif b_str == str(primary_fy_check[idx]):
                            fy_split_overrides.pop(idx, None)
                            active_split_overrides.pop(idx, None)
                            preserve_fy_brma = True
                            explicit_preserved_brma_rows.add(idx)

            carry_mask = np.array([i in carry_rows for i in range(n_hh)], dtype=bool)
            if carry_mask.all():
                fy_shadow_vars: list[str] = []
                for dv in UK_REDUNDANT_DERIVED_INPUTS:
                    if dv in simulation.tax_benefit_system.variables:
                        if dv == "brma" and (fy_split_overrides or preserve_fy_brma):
                            continue
                        dv_holder = simulation.get_holder(dv)
                        _forget_input_key(simulation, dv_holder, fy_period, branch)
                        if ancestor_branches and any(
                            dv_holder._get_array_from_storage(fy_period, ab) is not None
                            for ab in ancestor_branches
                        ):
                            fy_shadow_vars.append(dv)
                if (
                    fy_split_overrides or preserve_fy_brma
                ) and "brma" in simulation.tax_benefit_system.variables:
                    primary_fy = lookup_oas(
                        np.array(cur_fy_oas, dtype=str)
                    ).brma.tolist()
                    super_set_input(
                        "brma",
                        fy,
                        [fy_split_overrides.get(i, primary_fy[i]) for i in range(n_hh)],
                    )
                    inf_fy_brma = set(inferred_brma_slots.get(fy, set()))
                    for idx in carry_rows:
                        if idx in explicit_preserved_brma_rows:
                            inf_fy_brma.discard(idx)
                        else:
                            inf_fy_brma.add(idx)
                    if inf_fy_brma:
                        inferred_brma_slots[fy] = inf_fy_brma
                    else:
                        inferred_brma_slots.pop(fy, None)
                    simulation._inferred_brma_slots = inferred_brma_slots
                if fy_shadow_vars:
                    _patch_uk_derived_columns_for_rows(
                        simulation,
                        fy_period,
                        fy,
                        cur_fy_oas,
                        carry_mask,
                        super_set_input=super_set_input,
                        vars_to_patch=fy_shadow_vars,
                        split_brma_overrides=fy_split_overrides,
                    )
            else:
                _patch_uk_derived_columns_for_rows(
                    simulation,
                    fy_period,
                    fy,
                    cur_fy_oas,
                    carry_mask,
                    super_set_input=super_set_input,
                    input_keys=input_keys_now,
                    visible_branches=visible_branches,
                    split_brma_overrides=fy_split_overrides,
                )
                if _explicit_uk_input_array("brma", fy_period) is not None:
                    inf_fy_brma = set(inferred_brma_slots.get(fy, set()))
                    for idx in carry_rows:
                        if idx in explicit_preserved_brma_rows:
                            inf_fy_brma.discard(idx)
                        else:
                            inf_fy_brma.add(idx)
                    if inf_fy_brma:
                        inferred_brma_slots[fy] = inf_fy_brma
                    else:
                        inferred_brma_slots.pop(fy, None)
                    simulation._inferred_brma_slots = inferred_brma_slots

        # Invalidate all non-input calculated caches at or after the edited
        # period on THIS branch without deleting explicit future-year anchors
        # or post-init non-geography inputs (e.g. employment_income).
        keep_at_p = {"oa_code"} | set(shadow_vars)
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
                    if kb != branch:
                        continue
                    if not eternal and kp.start < p_obj.start:
                        continue
                    if var_name in keep_at_p and kp.start == p_obj.start:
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


def _normalize_flat_uk_enum_value(
    tax_benefit_system,
    key: str,
    raw_val: Any,
    *,
    blank_slots_out: set[tuple[str, str, int]] | None = None,
    default_year: str | None = None,
) -> Any:
    """Validate and canonicalize flat UK enum aliases (e.g. 'Scotland' -> 'SCOTLAND'),
    recording blank '' cells in ``blank_slots_out`` so carry-forward preserves prior years.
    """
    var_obj = tax_benefit_system.variables.get(key)
    enum_cls = getattr(var_obj, "possible_values", None)
    member_map = getattr(enum_cls, "_member_map_", {}) if enum_cls is not None else {}
    blank_placeholder = (
        "UNKNOWN"
        if "UNKNOWN" in member_map
        else (enum_cls._member_names_[0] if enum_cls is not None else "")
    )

    def _norm_one(v: Any, y_str: str | None, idx: int) -> Any:
        if _is_blank_uk_geo_value(key, v):
            if blank_slots_out is not None and y_str is not None:
                blank_slots_out.add((key, y_str, idx))
            return blank_placeholder
        decoded_v = _decode_uk_enum_value(key, v)
        res = resolve_oa_code({key: decoded_v})
        if not member_map:
            return decoded_v
        if hasattr(decoded_v, "name") and str(decoded_v.name) in member_map:
            return str(decoded_v.name)
        if isinstance(decoded_v, str):
            cand = decoded_v.strip().upper().replace(" ", "_").replace("-", "_")
            if cand in member_map:
                return cand
        attrs = lookup_oas(np.array([res.anchor], dtype=str))
        if hasattr(attrs, key):
            val_str = str(getattr(attrs, key)[0])
            if val_str in member_map:
                return val_str
        return decoded_v

    if isinstance(raw_val, Mapping):
        out = {}
        for p_k, p_val in raw_val.items():
            y_str = _period_to_year_str(p_k)
            if isinstance(p_val, (list, tuple, np.ndarray)):
                out[p_k] = [_norm_one(v, y_str, i) for i, v in enumerate(p_val)]
            else:
                out[p_k] = _norm_one(p_val, y_str, 0)
        return out
    if isinstance(raw_val, (list, tuple, np.ndarray)):
        return [_norm_one(v, default_year, i) for i, v in enumerate(raw_val)]
    return _norm_one(raw_val, default_year, 0)


def _prevalidate_flat_uk_geography(
    normalized_input: Mapping[str, Any],
    *,
    blank_flat_slots: set[tuple[str, str, int]],
    default_year: str | None,
) -> None:
    """Validate combined per-(year, row) flat UK geography constraints before mutating a simulation."""
    by_year_row: dict[tuple[str, int], dict[str, Any]] = {}
    for key, raw_val in normalized_input.items():
        if key not in UK_GEOGRAPHY_CONSTRAINT_VARIABLES or raw_val is None:
            continue
        if isinstance(raw_val, Mapping):
            items = [
                (_period_to_year_str(p_k) or str(p_k), p_v)
                for p_k, p_v in raw_val.items()
            ]
        else:
            items = [(default_year or "__scalar__", raw_val)]
        for y_str, p_val in items:
            if p_val is None:
                continue
            vals = (
                list(p_val) if isinstance(p_val, (list, tuple, np.ndarray)) else [p_val]
            )
            for idx, v in enumerate(vals):
                if (key, y_str, idx) in blank_flat_slots:
                    continue
                if _is_blank_uk_geo_value(key, v):
                    continue
                row = by_year_row.setdefault((y_str, idx), {})
                if key in row and _canonical_single_uk_constraint(
                    key, row[key]
                ) != _canonical_single_uk_constraint(key, v):
                    raise GeographyConflictError(
                        f"Conflicting {key} values within year {y_str}: "
                        f"{row[key]!r} vs {v!r}."
                    )
                row[key] = v
    for row in by_year_row.values():
        if row:
            resolve_oa_code(row)


def _is_populated_uk_simulation(simulation) -> bool:
    """Return True if ``simulation`` already holds any inputs or cached values."""
    if simulation is None or not getattr(simulation, "populations", None):
        return False
    if getattr(simulation, "_user_input_keys", None) or getattr(
        simulation, "_fast_cache", None
    ):
        return True
    for pop in simulation.populations.values():
        for holder in pop._holders.values():
            if holder.get_known_periods():
                return True
    return False


def _make_staged_uk_simulation(template, tax_benefit_system):
    """Create a fresh empty simulation of ``type(template)`` so subclass set_input
    validation (e.g. StoredDrawError) runs identically during staged rebuilds.
    """
    from policyengine_core.simulations.simulation import Simulation as CoreSimulation

    cls = type(template)
    staging = object.__new__(cls)
    CoreSimulation.__init__(
        staging,
        tax_benefit_system=tax_benefit_system,
        populations=tax_benefit_system.instantiate_entities(),
    )
    staging.input_variables = None
    staging._model_values = {}
    staging._cgt_input_provenance = {}
    staging._cgt_defaulted_periods = set()
    staging._cgt_operation_inputs = set()
    staging._cgt_calculation_depth = 0
    staging._cgt_warned_unused = False
    staging._isa_income_contracts = {}
    staging._savings_income_projection = None
    staging.built_from_dataset = False
    staging._uk_geo_post_init_ready = False
    return staging


def _commit_staged_uk_simulation(target, staging) -> None:
    """Atomically swap a successfully rebuilt staging simulation's state onto target."""
    target.build_from_populations(staging.populations)
    for pop in target.populations.values():
        for holder in pop._holders.values():
            holder.simulation = target
    target.branches = {}
    target._fast_cache = dict(getattr(staging, "_fast_cache", {}) or {})
    target.invalidated_caches = set()
    if hasattr(target, "_user_input_keys"):
        target._user_input_keys = set(getattr(staging, "_user_input_keys", set()))
    if hasattr(target, "_store_history") and hasattr(staging, "_store_history"):
        target._store_history = staging._store_history
    target._inferred_geo_slots = getattr(staging, "_inferred_geo_slots", {})
    target._inferred_brma_slots = getattr(staging, "_inferred_brma_slots", {})
    target._geo_barrier_slots = getattr(staging, "_geo_barrier_slots", {})
    target._explicit_move_slots = getattr(staging, "_explicit_move_slots", {})
    target._blank_oa_with_geo_slots = getattr(staging, "_blank_oa_with_geo_slots", {})
    target._dataset_year_geo_constraints = getattr(
        staging, "_dataset_year_geo_constraints", {}
    )
    if hasattr(staging, "built_from_dataset"):
        target.built_from_dataset = staging.built_from_dataset
    if getattr(target, "tax_benefit_system", None) is not None:
        target.tax_benefit_system.simulation = target
    target._uk_geo_post_init_ready = getattr(staging, "_uk_geo_post_init_ready", True)
    if getattr(target, "baseline", None) is not None:
        baseline_tbs = target.baseline.tax_benefit_system
        new_baseline = target.get_branch("baseline")
        new_baseline.built_from_dataset = getattr(target, "built_from_dataset", False)
        new_baseline.trace = target.trace
        new_baseline.tracer = target.tracer
        new_baseline.tax_benefit_system = baseline_tbs
        if hasattr(new_baseline, "_bind_to_tax_benefit_system"):
            new_baseline._bind_to_tax_benefit_system()
        new_baseline.tax_benefit_system.simulation = new_baseline
        if hasattr(target, "input_variables") and target.input_variables is not None:
            new_baseline.input_variables = list(target.input_variables)
        if hasattr(new_baseline, "changed_from_baseline"):
            new_baseline.changed_from_baseline = False
        target.baseline = new_baseline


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
        call_input = input_dict
        blank_flat_slots: set[tuple[str, str, int]] = set()
        if getattr(tax_benefit_system, "_uk_geography_spine", False) and isinstance(
            input_dict, Mapping
        ):
            from microcosm.geo.countries.uk import UK_COLUMN_ALIASES

            default_year = _period_to_year_str(self.default_period)
            normalized_input = dict(input_dict)

            # Remap accepted UK OA alias variable names (la_code_oa, region_code_oa,
            # constituency_code_oa) to their canonical UK TaxBenefitSystem variable names.
            def _to_year_keyed_map(canonical_key: str, raw_v: Any) -> dict[str, Any]:
                if isinstance(raw_v, Mapping):
                    out_map: dict[str, Any] = {}
                    for k, v in raw_v.items():
                        y_k = _period_to_year_str(k) or str(k)
                        if _is_blank_uk_geo_value(canonical_key, v):
                            continue
                        if y_k in out_map and _canonical_single_uk_constraint(
                            canonical_key, out_map[y_k]
                        ) != _canonical_single_uk_constraint(canonical_key, v):
                            raise GeographyConflictError(
                                f"Conflicting {canonical_key} values within year {y_k}: "
                                f"{out_map[y_k]!r} vs {v!r}."
                            )
                        out_map[y_k] = v
                    return out_map
                if _is_blank_uk_geo_value(canonical_key, raw_v):
                    return {}
                return {default_year or "2025": raw_v}

            for alias_key, canonical_key in UK_COLUMN_ALIASES.items():
                if alias_key not in normalized_input:
                    continue
                alias_val = normalized_input.pop(alias_key)
                if canonical_key not in normalized_input or _is_blank_uk_geo_value(
                    canonical_key, normalized_input[canonical_key]
                ):
                    normalized_input[canonical_key] = (
                        _to_year_keyed_map(canonical_key, alias_val)
                        if isinstance(alias_val, Mapping)
                        else alias_val
                    )
                elif not _is_blank_uk_geo_value(canonical_key, alias_val):
                    existing_map = _to_year_keyed_map(
                        canonical_key, normalized_input[canonical_key]
                    )
                    alias_map = _to_year_keyed_map(canonical_key, alias_val)
                    merged_alias = dict(existing_map)
                    for p_k, p_v in alias_map.items():
                        if _is_blank_uk_geo_value(canonical_key, p_v):
                            continue
                        if p_k in merged_alias and not _is_blank_uk_geo_value(
                            canonical_key, merged_alias[p_k]
                        ):
                            cur_v = merged_alias[p_k]
                            cur_is_seq = isinstance(cur_v, (list, tuple, np.ndarray))
                            new_is_seq = isinstance(p_v, (list, tuple, np.ndarray))
                            if cur_is_seq or new_is_seq:
                                c_list = list(cur_v) if cur_is_seq else [cur_v]
                                n_list = list(p_v) if new_is_seq else [p_v]
                                n_len = max(len(c_list), len(n_list))
                                if len(c_list) == 1 and n_len > 1:
                                    c_list = c_list * n_len
                                if len(n_list) == 1 and n_len > 1:
                                    n_list = n_list * n_len
                                if len(c_list) != len(n_list):
                                    raise GeographyConflictError(
                                        f"Conflicting {alias_key} and {canonical_key} lengths "
                                        f"for {p_k}: {len(n_list)} vs {len(c_list)}."
                                    )
                                row_merged = []
                                for cv, nv in zip(c_list, n_list):
                                    c_blank = _is_blank_uk_geo_value(canonical_key, cv)
                                    n_blank = _is_blank_uk_geo_value(canonical_key, nv)
                                    if c_blank:
                                        row_merged.append(nv)
                                    elif n_blank:
                                        row_merged.append(cv)
                                    elif _canonical_single_uk_constraint(
                                        canonical_key, cv
                                    ) == _canonical_single_uk_constraint(
                                        canonical_key, nv
                                    ):
                                        row_merged.append(cv)
                                    else:
                                        try:
                                            res_pair = resolve_oa_code(
                                                {canonical_key: cv, alias_key: nv}
                                            )
                                            canon_attr = str(
                                                res_pair.attributes.get(
                                                    canonical_key, ""
                                                )
                                                or ""
                                            ).strip()
                                            cv_u = str(cv).strip().upper()
                                            nv_u = str(nv).strip().upper()
                                            if (
                                                canon_attr
                                                and cv_u != canon_attr.upper()
                                            ):
                                                row_merged.append(cv)
                                            elif (
                                                canon_attr
                                                and nv_u != canon_attr.upper()
                                            ):
                                                row_merged.append(nv)
                                            else:
                                                row_merged.append(canon_attr or cv)
                                        except GeographyConflictError:
                                            raise GeographyConflictError(
                                                f"Conflicting {alias_key} and {canonical_key} values "
                                                f"for {p_k}: {nv!r} vs {cv!r}."
                                            )
                                merged_alias[p_k] = row_merged
                                continue
                            if _canonical_single_uk_constraint(
                                canonical_key, cur_v
                            ) != _canonical_single_uk_constraint(canonical_key, p_v):
                                try:
                                    res_pair = resolve_oa_code(
                                        {canonical_key: cur_v, alias_key: p_v}
                                    )
                                    canon_attr = str(
                                        res_pair.attributes.get(canonical_key, "") or ""
                                    ).strip()
                                    cur_u = str(cur_v).strip().upper()
                                    pv_u = str(p_v).strip().upper()
                                    if canon_attr and cur_u != canon_attr.upper():
                                        merged_alias[p_k] = cur_v
                                    elif canon_attr and pv_u != canon_attr.upper():
                                        merged_alias[p_k] = p_v
                                    else:
                                        merged_alias[p_k] = canon_attr or cur_v
                                    continue
                                except GeographyConflictError:
                                    raise GeographyConflictError(
                                        f"Conflicting {alias_key} and {canonical_key} values "
                                        f"for {p_k}: {p_v!r} vs {cur_v!r}."
                                    )
                        merged_alias[p_k] = p_v
                    normalized_input[canonical_key] = merged_alias

            for key, raw_val in list(normalized_input.items()):
                if key not in UK_GEOGRAPHY_CONSTRAINT_VARIABLES:
                    continue
                if key in ("region", "country", "local_authority", "brma"):
                    normalized_input[key] = _normalize_flat_uk_enum_value(
                        tax_benefit_system,
                        key,
                        raw_val,
                        blank_slots_out=blank_flat_slots,
                        default_year=default_year,
                    )
                    continue
                if isinstance(raw_val, Mapping):
                    new_map = dict(raw_val)
                    changed_map = False
                    for p_k, p_val in raw_val.items():
                        vals = (
                            list(p_val)
                            if isinstance(p_val, (list, tuple, np.ndarray))
                            else [p_val]
                        )
                        for v in vals:
                            if not _is_blank_uk_geo_value(key, v):
                                resolve_oa_code({key: v})
                        if p_val is None:
                            new_map[p_k] = ""
                            changed_map = True
                        elif isinstance(p_val, (list, tuple, np.ndarray)) and any(
                            v is None for v in p_val
                        ):
                            new_map[p_k] = ["" if v is None else v for v in p_val]
                            changed_map = True
                    if changed_map:
                        normalized_input[key] = new_map
                else:
                    vals = (
                        list(raw_val)
                        if isinstance(raw_val, (list, tuple, np.ndarray))
                        else [raw_val]
                    )
                    for v in vals:
                        if not _is_blank_uk_geo_value(key, v):
                            resolve_oa_code({key: v})
                    if raw_val is None:
                        normalized_input[key] = ""
                    elif isinstance(raw_val, (list, tuple, np.ndarray)) and any(
                        v is None for v in raw_val
                    ):
                        normalized_input[key] = [
                            "" if v is None else v for v in raw_val
                        ]
            _prevalidate_flat_uk_geography(
                normalized_input,
                blank_flat_slots=blank_flat_slots,
                default_year=default_year,
            )
            call_input = normalized_input
        is_uk = getattr(tax_benefit_system, "_uk_geography_spine", False)
        use_staging = is_uk and _is_populated_uk_simulation(simulation)
        if use_staging:
            try:
                from policyengine_core.simulations.simulation import (
                    refuse_on_read_only,
                )

                refuse_on_read_only(
                    simulation, "SimulationBuilder.build_from_variables"
                )
            except ImportError:
                pass
        prev_tbs_sim = getattr(tax_benefit_system, "simulation", None)
        try:
            target_sim = (
                _make_staged_uk_simulation(simulation, tax_benefit_system)
                if use_staging
                else simulation
            )
            if target_sim is not None:
                target_sim._uk_geo_post_init_ready = False
            sim = original_build_from_variables(
                self, tax_benefit_system, call_input, target_sim
            )
            if is_uk:
                resolve_simulation_geography(
                    sim,
                    default_period=self.default_period,
                    blank_flat_slots=blank_flat_slots or None,
                )
                sim._uk_geo_post_init_ready = True
                if use_staging:
                    _commit_staged_uk_simulation(simulation, sim)
                    return simulation
            return sim
        except Exception:
            if use_staging:
                tax_benefit_system.simulation = prev_tbs_sim
            raise

    def wrapped_build_from_entities(
        self, tax_benefit_system, input_dict, simulation=None
    ):
        is_uk = getattr(tax_benefit_system, "_uk_geography_spine", False)
        axis_targets_by_var_year = {}
        axis_targets_any_year = {}
        proto_hh_count = None
        proto_supplied_var_years = {}
        call_input = input_dict
        local_inferred_slots: dict[str, set[int]] | None = None
        local_inferred_brma_slots: dict[str, set[int]] | None = None
        local_year_geo_constraints: dict[str, dict[int, dict[str, Any]]] | None = None
        if is_uk:
            (
                axis_targets_by_var_year,
                axis_targets_any_year,
                proto_hh_count,
                proto_supplied_var_years,
            ) = _extract_uk_axis_context(input_dict, default_period=self.default_period)
            if isinstance(input_dict, _PreprocessedUKSituation):
                local_inferred_slots = getattr(input_dict, "_inferred_geo_slots", None)
                local_inferred_brma_slots = getattr(
                    input_dict, "_inferred_brma_slots", None
                )
                local_year_geo_constraints = getattr(
                    input_dict, "_dataset_year_geo_constraints", None
                )
            elif isinstance(input_dict, Mapping):
                local_inferred_slots = {}
                local_inferred_brma_slots = {}
                local_year_geo_constraints = {}
                call_input = resolve_situation_geography(
                    input_dict,
                    default_period=self.default_period,
                    inferred_slots_out=local_inferred_slots,
                    inferred_brma_slots_out=local_inferred_brma_slots,
                    year_geo_constraints_out=local_year_geo_constraints,
                )
        use_staging = is_uk and _is_populated_uk_simulation(simulation)
        if use_staging:
            try:
                from policyengine_core.simulations.simulation import (
                    refuse_on_read_only,
                )

                refuse_on_read_only(simulation, "SimulationBuilder.build_from_entities")
            except ImportError:
                pass
        prev_tbs_sim = getattr(tax_benefit_system, "simulation", None)
        try:
            target_sim = (
                _make_staged_uk_simulation(simulation, tax_benefit_system)
                if use_staging
                else simulation
            )
            if target_sim is not None:
                target_sim._uk_geo_post_init_ready = False
            sim = original_build_from_entities(
                self, tax_benefit_system, call_input, target_sim
            )
            if is_uk:
                n_hh = sim.household.count
                expand_copies = (
                    n_hh // proto_hh_count
                    if (
                        proto_hh_count
                        and proto_hh_count > 0
                        and n_hh > proto_hh_count
                        and n_hh % proto_hh_count == 0
                    )
                    else 1
                )
                if local_inferred_slots is not None:
                    if expand_copies > 1 and proto_hh_count:
                        sim._inferred_geo_slots = {
                            k: {
                                c * proto_hh_count + i
                                for c in range(expand_copies)
                                for i in v
                            }
                            for k, v in local_inferred_slots.items()
                        }
                    else:
                        sim._inferred_geo_slots = {
                            k: set(v) for k, v in local_inferred_slots.items()
                        }
                if local_inferred_brma_slots is not None:
                    if expand_copies > 1 and proto_hh_count:
                        sim._inferred_brma_slots = {
                            k: {
                                c * proto_hh_count + i
                                for c in range(expand_copies)
                                for i in v
                            }
                            for k, v in local_inferred_brma_slots.items()
                        }
                    else:
                        sim._inferred_brma_slots = {
                            k: set(v) for k, v in local_inferred_brma_slots.items()
                        }
                if local_year_geo_constraints is not None:
                    if expand_copies > 1 and proto_hh_count:
                        sim._dataset_year_geo_constraints = {
                            k: {
                                c * proto_hh_count + i: dict(c_dict)
                                for c in range(expand_copies)
                                for i, c_dict in row_map.items()
                            }
                            for k, row_map in local_year_geo_constraints.items()
                        }
                    else:
                        sim._dataset_year_geo_constraints = {
                            k: {i: dict(c_dict) for i, c_dict in row_map.items()}
                            for k, row_map in local_year_geo_constraints.items()
                        }
                resolve_simulation_geography(
                    sim,
                    axis_targets_by_var_year=axis_targets_by_var_year or None,
                    axis_targets_any_year=axis_targets_any_year or None,
                    proto_hh_count=proto_hh_count,
                    proto_supplied_var_years=proto_supplied_var_years or None,
                    default_period=self.default_period,
                )
                sim._uk_geo_post_init_ready = True
                if use_staging:
                    _commit_staged_uk_simulation(simulation, sim)
                    return simulation
            return sim
        except Exception:
            if use_staging:
                tax_benefit_system.simulation = prev_tbs_sim
            raise

    from policyengine_core.simulations.simulation import Simulation as CoreSimulation

    original_core_set_input = CoreSimulation.set_input

    def wrapped_core_set_input(self, variable_name, period, value):
        if (
            getattr(self, "_uk_geo_post_init_ready", False)
            and not hasattr(self, "_record_stored_inputs")
            and getattr(self.tax_benefit_system, "_uk_geography_spine", False)
            and not getattr(self, "_syncing_geo_input", False)
            and not getattr(self, "_loading_dataset", False)
            and variable_name in UK_GEOGRAPHY_CONSTRAINT_VARIABLES
        ):
            prepared = prepare_post_init_geography_input(
                self, variable_name, period, value
            )
            if prepared is not None:
                apply_post_init_geography_input(
                    self,
                    lambda vn, p, v: original_core_set_input(self, vn, p, v),
                    prepared,
                )
                return
        return original_core_set_input(self, variable_name, period, value)

    CoreSimulation.set_input = wrapped_core_set_input
    SimulationBuilder.build_from_variables = wrapped_build_from_variables
    SimulationBuilder.build_from_entities = wrapped_build_from_entities
    _UK_GEOGRAPHY_SYNC_INSTALLED = True


def reconcile_uk_household_frame_for_scoping(
    hh_df,
    year: int,
    requested_cols: Iterable[str] | None = None,
    *,
    obs_hh_df=None,
    obs_year: int | None = None,
):
    """Return a shallow copy of ``hh_df`` with UK geography columns reconciled natively.

    Runs policyengine-uk's own dataset loader + OA reconciliation (including default-BRMA
    anchors, nullable Int64/Float64 enum decoding, alias canonicalization, observed-year
    carry/move/stale-column rules, and historical LocalAuthority enum membership) on a
    minimal geography-only dataset.
    """
    import pandas as pd

    from policyengine_uk.data.dataset_schema import (
        UKMultiYearDataset,
        UKSingleYearDataset,
    )
    from policyengine_uk.simulation import Simulation
    from policyengine_uk.system import system

    n_hh = len(hh_df)
    if n_hh == 0:
        return hh_df.copy()

    uk_native_oa_aliases = {
        "la_code_oa": "local_authority_code",
        "constituency_code_oa": "constituency_code",
        "region_code_oa": "region_code",
    }
    uk_legacy_scoping_aliases = {
        "region_name": "region",
        "la_code": "local_authority_code",
    }
    uk_passthrough_aliases = {**uk_native_oa_aliases, **uk_legacy_scoping_aliases}
    uk_geo_vars = (
        set(UK_GEOGRAPHY_CONSTRAINT_VARIABLES)
        | set(uk_passthrough_aliases.keys())
        | {"oa_code"}
    )
    target_cols = (set(hh_df.columns) | set(requested_cols or ())) & uk_geo_vars
    if not target_cols:
        return hh_df.copy()

    def _build_minimal_single(yr: int, frame) -> UKSingleYearDataset:
        df_f = pd.DataFrame(frame).reset_index(drop=True)
        n_rows = len(df_f)
        if "household_id" in df_f.columns:
            ids = df_f["household_id"].to_numpy()
        else:
            ids = np.arange(1, n_rows + 1, dtype=np.int64)
        hh_min: dict[str, Any] = {
            "household_id": ids,
            "household_weight": np.ones(n_rows, dtype=np.float64),
            "council_tax": np.zeros(n_rows, dtype=np.float64),
            "rent": np.zeros(n_rows, dtype=np.float64),
            "tenure_type": np.full(n_rows, "OWNED_OUTRIGHT", dtype=object),
        }
        for col in df_f.columns:
            if col not in uk_geo_vars:
                continue
            if col in system.variables or col in uk_passthrough_aliases:
                hh_min[col] = df_f[col]
        return UKSingleYearDataset(
            fiscal_year=int(yr),
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "age": np.full(n_rows, 35.0, dtype=np.float64),
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(hh_min),
        )

    hh_ids_raw = (
        hh_df["household_id"].to_numpy(dtype=object).tolist()
        if "household_id" in hh_df.columns
        else list(range(1, n_hh + 1))
    )
    surrogate_ids = np.arange(1, n_hh + 1, dtype=np.int64)

    def _norm_id_key(val: Any) -> Any:
        if isinstance(val, bytes):
            val = val.decode("utf-8", errors="replace")
        if isinstance(val, str):
            s = val.strip()
            if s.isdigit():
                return int(s)
            try:
                f = float(s)
                if f.is_integer():
                    return int(f)
            except ValueError:
                pass
            return s
        if isinstance(val, (int, np.integer)) and not isinstance(val, bool):
            return int(val)
        if isinstance(val, (float, np.floating)):
            return int(val) if float(val).is_integer() else float(val)
        return str(val).strip()

    use_multi = False
    obs_aligned = None
    if (
        obs_hh_df is not None
        and obs_year is not None
        and int(obs_year) < int(year)
        and "household_id" in hh_df.columns
        and "household_id" in obs_hh_df.columns
    ):
        obs_pdf = pd.DataFrame(obs_hh_df)
        obs_exact_idx = pd.Index(
            obs_pdf["household_id"].to_numpy(dtype=object).tolist(), dtype=object
        )
        hh_exact_idx = pd.Index(hh_ids_raw, dtype=object)
        if obs_exact_idx.is_unique and hh_exact_idx.isin(obs_exact_idx).all():
            obs_by_id = obs_pdf.copy()
            obs_by_id.index = obs_exact_idx
            obs_aligned = obs_by_id.reindex(hh_exact_idx).reset_index(drop=True)
            obs_aligned["household_id"] = surrogate_ids
            use_multi = True
        else:
            obs_norm_idx = pd.Index(
                [_norm_id_key(v) for v in obs_exact_idx.tolist()], dtype=object
            )
            hh_norm_idx = pd.Index([_norm_id_key(v) for v in hh_ids_raw], dtype=object)
            if (
                obs_norm_idx.is_unique
                and hh_norm_idx.is_unique
                and hh_norm_idx.isin(obs_norm_idx).any()
            ):
                obs_by_norm = obs_pdf.copy()
                obs_by_norm.index = obs_norm_idx
                obs_aligned = obs_by_norm.reindex(hh_norm_idx).reset_index(drop=True)
                obs_aligned["household_id"] = surrogate_ids
                use_multi = True
            elif obs_exact_idx.is_unique and hh_exact_idx.isin(obs_exact_idx).any():
                obs_by_id = obs_pdf.copy()
                obs_by_id.index = obs_exact_idx
                obs_aligned = obs_by_id.reindex(hh_exact_idx).reset_index(drop=True)
                obs_aligned["household_id"] = surrogate_ids
                use_multi = True

    cur_surrogate_df = hh_df.copy().reset_index(drop=True)
    cur_surrogate_df["household_id"] = surrogate_ids
    if use_multi and obs_aligned is not None:
        ds_obj: Any = UKMultiYearDataset(
            datasets=[
                _build_minimal_single(int(obs_year), obs_aligned),
                _build_minimal_single(int(year), cur_surrogate_df),
            ]
        )
    else:
        ds_obj = UKMultiYearDataset(
            datasets=[_build_minimal_single(int(year), cur_surrogate_df)]
        )

    sim = Simulation(dataset=ds_obj)
    order = pd.Index(sim.populations["household"].ids).get_indexer(surrogate_ids)
    out = hh_df.copy()
    for col in sorted(target_cols):
        live_var = uk_passthrough_aliases.get(col, col)
        if live_var not in sim.tax_benefit_system.variables:
            continue
        calc = sim.calculate(live_var, int(year), decode_enums=True)
        vals = np.asarray(calc, dtype=object)[order]
        var_def = sim.tax_benefit_system.variables[live_var]
        if (
            col in out.columns
            and pd.api.types.is_numeric_dtype(out[col].dtype)
            and getattr(var_def, "possible_values", None) is not None
        ):
            encoded = var_def.possible_values.encode(np.asarray(vals, dtype=str))
            out[col] = np.asarray(encoded.view(np.ndarray), dtype=np.int64)
            continue
        if live_var == "oa_code":
            vals = np.array(
                [
                    (v.decode("utf-8") if isinstance(v, bytes) else str(v))
                    .strip()
                    .upper()
                    for v in vals.tolist()
                ],
                dtype=object,
            )
        out[col] = vals
    return out


__all__ = [
    "GeographyConflictError",
    "ResolvedGeography",
    "UK_GEOGRAPHY_CONSTRAINT_VARIABLES",
    "UK_REDUNDANT_DERIVED_INPUTS",
    "decode_uk_enum_value",
    "default_uk_oa_code",
    "install_geography_spine_sync",
    "load_oa_spine",
    "lookup_oas",
    "resolve_oa_code",
    "resolve_simulation_geography",
    "resolve_situation_geography",
]
