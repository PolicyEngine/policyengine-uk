"""Export recorded inputs without treating formulas or caches as provenance."""

import pandas as pd

from policyengine_uk.utils.supplied_inputs import (
    EXPORTED_MODEL_VALUES,
    _is_model_value,
)


def _recorded_array(simulation, variable, period, branch_names, input_keys):
    holder = simulation.get_holder(variable)
    for branch_name in branch_names:
        key = (variable, branch_name, period)
        if key not in input_keys or not holder._stores_user_input(period, branch_name):
            continue
        # Core reads the recorded input from the tier that still stores it,
        # so a value calculated in memory cannot hide an input stored on disk.
        values = simulation._get_recorded_input_array(variable, period)
        # Core's reader chooses this same first surviving branch. Match the
        # model marker to that source, not another branch whose input happens
        # to have the same numeric value.
        if values is None or (
            variable not in EXPORTED_MODEL_VALUES
            and _is_model_value(simulation, key, values)
        ):
            return None
        return values
    return None


def input_dataframe(simulation):
    """Project actual supplied arrays to people, including formula overrides.

    The simulation's existing input record, storage marks and UK model-value
    markers remain authoritative, except that ``EXPORTED_MODEL_VALUES`` are
    exported too. Export calculates only the rows of households a situation gave
    no value for an input it exports, and records no data.
    """
    branch_names = simulation._get_visible_branch_names()
    input_keys = getattr(simulation, "_user_input_keys", set())
    periods_by_variable = {}
    for variable, branch_name, period in input_keys:
        if branch_name in branch_names:
            periods_by_variable.setdefault(variable, set()).add(period)

    columns = {}
    for name, variable in simulation.tax_benefit_system.variables.items():
        for period in sorted(periods_by_variable.get(name, ()), key=str):
            if variable.definition_period != period.unit:
                continue
            values = _recorded_array(simulation, name, period, branch_names, input_keys)
            if values is not None:
                columns[f"{name}__{period}"] = simulation.map_result(
                    simulation.input_to_export(name, period, values),
                    variable.entity.key,
                    simulation.persons.entity.key,
                )
    return pd.DataFrame(columns)
