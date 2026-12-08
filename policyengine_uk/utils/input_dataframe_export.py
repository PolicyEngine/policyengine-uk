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
    entity_export_ids: dict[str, np.ndarray] = {}
    id_var_to_entity = {
        "person_id": "person",
        "benunit_id": "benunit",
        "household_id": "household",
        "person_benunit_id": "benunit",
        "person_household_id": "household",
    }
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
        collided = False
        for period in sorted(periods_by_variable.get(id_var, ()), key=str):
            rec = _recorded_array(simulation, id_var, period, branch_names, input_keys)
            if rec is not None and len(np.unique(np.asarray(rec))) < n_ent:
                collided = True
                break
        if not collided and entity != "person":
            link_var = f"person_{entity}_id"
            for period in sorted(periods_by_variable.get(link_var, ()), key=str):
                rec = _recorded_array(
                    simulation, link_var, period, branch_names, input_keys
                )
                if rec is not None and len(np.unique(np.asarray(rec))) < n_ent:
                    collided = True
                    break
        if collided:
            entity_export_ids[entity] = np.arange(1, n_ent + 1, dtype=np.int64)

    columns = {}
    for name, variable in simulation.tax_benefit_system.variables.items():
        for period in sorted(periods_by_variable.get(name, ()), key=str):
            if variable.definition_period != period.unit:
                continue
            values = _recorded_array(simulation, name, period, branch_names, input_keys)
            if values is not None:
                target_entity = id_var_to_entity.get(name)
                if target_entity in entity_export_ids:
                    if target_entity == "person":
                        columns[f"{name}__{period}"] = entity_export_ids["person"]
                    else:
                        columns[f"{name}__{period}"] = simulation.map_result(
                            entity_export_ids[target_entity],
                            target_entity,
                            simulation.persons.entity.key,
                        )
                else:
                    columns[f"{name}__{period}"] = simulation.map_result(
                        values, variable.entity.key, simulation.persons.entity.key
                    )
    return pd.DataFrame(columns)
