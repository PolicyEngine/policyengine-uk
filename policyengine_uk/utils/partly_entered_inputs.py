"""Inputs that a situation gives for some people or families only.

policyengine-core stores an input as one array for the whole simulation. When
a situation gives a variable for one row, core fills the others with the
variable's default, and the engine then reads that array instead of the
variable's formula. So an entry for one home would switch off what the model
works out for another.

For the variables in ``PARTLY_ENTERED_INPUTS``, ``record_omitted_rows`` notes
the rows a situation gave nothing for, and ``rows_entered`` gives the others.
A formula that reads one of them through ``entered_or_worked_out`` gets the
entered value where there is one and the variable's own formula elsewhere.
``Simulation.calculate`` still returns the stored array.

The record is the one that the State Pension split keeps on its holders
(``utils.state_pension.record_split_omissions``). Clones, branches and
household subsets carry it, and an array stored later covers every row, so
``Simulation._record_input`` drops it.
"""

import numpy as np
from policyengine_core.periods import period as period_

from policyengine_uk.utils.state_pension import _abolished

PARTLY_ENTERED_INPUTS = frozenset(
    {
        "housing_benefit_severe_disability_premium_before_hospital_rules",
        "income_support_severe_disability_premium",
        "pays_rent_to_householder",
    }
)


def record_omitted_rows(simulation, situation, builder) -> None:
    """Note which rows a situation gives no value for, by stored period."""
    for name in PARTLY_ENTERED_INPUTS & set(builder.input_buffer):
        population = simulation.get_variable_population(name)
        plural = population.entity.plural
        # Before any axes, which repeat these rows in order.
        rows = builder.entity_counts[plural]
        if rows < 2:
            continue
        given = []
        for row, inputs in enumerate((situation.get(plural) or {}).values()):
            values = (inputs or {}).get(name)
            if not isinstance(values, dict):
                values = {builder.default_period: values}
            given += [
                (period_(when), row)
                for when, value in values.items()
                if value is not None
            ]
        for axis in (axis for group in builder.axes for axis in group):
            if axis["name"] == name:
                when = axis.get("period") or builder.default_period
                given.append((period_(when), axis.get("index", 0)))
        holder = population.get_holder(name)
        omissions = {}
        for stored in holder.get_input_periods("default"):
            missing = np.ones(rows, dtype=bool)
            for when, row in given:
                if when.start <= stored.stop and stored.start <= when.stop:
                    missing[row] = False
            if missing.any():
                omissions["default", stored] = np.tile(
                    missing, population.count // rows
                )
        if omissions:
            holder._split_omissions = omissions


def rows_entered(population, name, period):
    """The rows whose stored value was entered. Every row, unless a situation
    gave the input for some rows only."""
    holder = population.get_holder(name)
    omissions = getattr(holder, "_split_omissions", None) or {}
    branch = holder._branch_storing(period, population.simulation.branch_name)
    missing = omissions.get((branch, period))
    return np.ones(population.count, dtype=bool) if missing is None else ~missing


def switched_off(population, name, period) -> bool:
    """Whether a reform neutralises or abolishes ``name``, which is then zero
    for everyone, whatever was entered."""
    simulation = population.simulation
    variable = simulation.tax_benefit_system.get_variable(name)
    return variable.is_neutralized or _abolished(simulation, name, period)


def entered_or_worked_out(population, name, period):
    """The entered value of ``name`` in the rows it was given for, and what its
    formula gives in the others."""
    value = population(name, period)
    entered = rows_entered(population, name, period)
    if entered.all() or switched_off(population, name, period):
        return value
    simulation = population.simulation
    variable = simulation.tax_benefit_system.get_variable(name)
    worked_out = simulation._run_formula(variable, population, period)
    return value if worked_out is None else np.where(entered, value, worked_out)
