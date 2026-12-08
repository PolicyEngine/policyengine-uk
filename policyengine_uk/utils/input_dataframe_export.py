"""Export recorded inputs without treating formulas or caches as provenance."""

import pandas as pd

from policyengine_uk.utils.supplied_inputs import _is_model_value


def _legacy_recorded_array(holder, period, branch_name):
    """Read the surviving input tier on Core 3.32.27.

    Core 3.33.2 supplies ``Simulation._get_recorded_input_array``. The
    supported minimum instead exposes only the holder's combined predicate;
    mirror its recorded-location/has/not-derived checks before reading a tier.
    An ordinary holder read would let a calculated memory value hide an input
    still stored on disk.
    """
    recorded = getattr(holder, "_user_input_storage", {}).get(
        (branch_name, str(period))
    )
    locations = recorded[1] if recorded is not None else {"memory", "disk"}
    for location, storage in (
        ("memory", holder._memory_storage),
        ("disk", holder._disk_storage),
    ):
        if (
            location in locations
            and storage is not None
            and storage.has(period, branch_name)
            and not storage.is_derived(period, branch_name)
        ):
            return storage.get(period, branch_name)
    return None


def _recorded_array(simulation, variable, period, branch_names, input_keys):
    holder = simulation.get_holder(variable)
    for branch_name in branch_names:
        key = (variable, branch_name, period)
        if key not in input_keys or not holder._stores_user_input(period, branch_name):
            continue
        reader = getattr(simulation, "_get_recorded_input_array", None)
        values = (
            reader(variable, period)
            if reader is not None
            else _legacy_recorded_array(holder, period, branch_name)
        )
        # The Core reader and the fallback choose this same first surviving
        # branch. Match the model marker to that source, not another branch
        # whose input happens to have the same numeric value.
        if values is None or _is_model_value(simulation, key, values):
            return None
        return values
    return None


def input_dataframe(simulation):
    """Project actual supplied arrays to people, including formula overrides.

    The simulation's existing input record, storage marks and UK model-value
    markers remain authoritative. Export neither calculates nor records data.
    """
    branch_names = simulation._get_visible_branch_names()
    input_keys = getattr(simulation, "_user_input_keys", set())
    periods_by_variable = {}
    for variable, branch_name, period in input_keys:
        if branch_name in branch_names:
            periods_by_variable.setdefault(variable, set()).add(period)

    # When distinct string/object entity IDs (e.g. "1" and "001") collided after
    # integer coercion in the ID variable holders, synthesize collision-free
    # 64-bit integer export IDs per entity slot so reload preserves every group.
    import numpy as np

    pops = getattr(simulation, "populations", None) or {}
    entity_period_export_ids: dict[tuple[str, object], np.ndarray] = {}
    id_var_to_entity = {
        "person_id": "person",
        "benunit_id": "benunit",
        "household_id": "household",
        "person_benunit_id": "benunit",
        "person_household_id": "household",
    }

    def _dedupe_int_ids(collided_rec: np.ndarray) -> np.ndarray:
        n_ent = len(collided_rec)
        used_ints: set[int] = set()
        next_fresh = int(collided_rec.max()) + 1 if n_ent > 0 else 1
        out_ids = np.empty(n_ent, dtype=np.int64)
        for idx, v in enumerate(collided_rec.tolist()):
            if v not in used_ints:
                out_ids[idx] = v
                used_ints.add(v)
            else:
                while next_fresh in used_ints:
                    next_fresh += 1
                out_ids[idx] = next_fresh
                used_ints.add(next_fresh)
                next_fresh += 1
        return out_ids

    for entity, id_var in (
        ("person", "person_id"),
        ("benunit", "benunit_id"),
        ("household", "household_id"),
    ):
        if entity not in pops:
            continue
        pop_ids = np.asarray(pops[entity].ids)
        n_ent = len(pop_ids)
        if n_ent <= 1:
            continue
        link_var = None if entity == "person" else f"person_{entity}_id"
        all_periods = set(periods_by_variable.get(id_var, ()))
        if link_var is not None:
            all_periods |= set(periods_by_variable.get(link_var, ()))
        for period in sorted(all_periods, key=str):
            collided_rec = None
            rec = _recorded_array(simulation, id_var, period, branch_names, input_keys)
            if rec is not None and len(np.unique(np.asarray(rec))) < n_ent:
                collided_rec = np.asarray(rec, dtype=np.int64)
            elif link_var is not None:
                lrec = _recorded_array(
                    simulation, link_var, period, branch_names, input_keys
                )
                if lrec is not None and len(np.unique(np.asarray(lrec))) < n_ent:
                    members_ent = np.asarray(pops[entity].members_entity_id).tolist()
                    rec_list = np.asarray(lrec, dtype=np.int64).tolist()
                    ent_vals = np.zeros(n_ent, dtype=np.int64)
                    seen_ent: set[int] = set()
                    for p_i, e_i in enumerate(members_ent):
                        if (
                            0 <= e_i < n_ent
                            and e_i not in seen_ent
                            and p_i < len(rec_list)
                        ):
                            ent_vals[e_i] = rec_list[p_i]
                            seen_ent.add(e_i)
                    collided_rec = ent_vals
            if collided_rec is not None:
                entity_period_export_ids[(entity, period)] = _dedupe_int_ids(
                    collided_rec
                )

    columns = {}
    for name, variable in simulation.tax_benefit_system.variables.items():
        for period in sorted(periods_by_variable.get(name, ()), key=str):
            if variable.definition_period != period.unit:
                continue
            values = _recorded_array(simulation, name, period, branch_names, input_keys)
            if values is not None:
                target_entity = id_var_to_entity.get(name)
                if (
                    target_entity is not None
                    and (target_entity, period) in entity_period_export_ids
                ):
                    exp_ids = entity_period_export_ids[(target_entity, period)]
                    if target_entity == "person":
                        columns[f"{name}__{period}"] = exp_ids
                    else:
                        columns[f"{name}__{period}"] = simulation.map_result(
                            exp_ids,
                            target_entity,
                            simulation.persons.entity.key,
                        )
                else:
                    columns[f"{name}__{period}"] = simulation.map_result(
                        values, variable.entity.key, simulation.persons.entity.key
                    )
    return pd.DataFrame(columns)
