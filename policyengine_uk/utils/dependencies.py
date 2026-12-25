import re
from contextlib import contextmanager
from types import MethodType
from typing import Any, NamedTuple

import numpy as np
from policyengine_core import periods
from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_core.enums import EnumArray
from policyengine_core.variables import QuantityType
from policyengine_uk.system import system
from policyengine_uk.utils.supplied_inputs import (
    _stored_as_input,
    _supplied_value,
    copy_model_values,
    record_model_value,
    same_array,
)
import plotly.express as px
import pandas as pd
from plotly import graph_objects as go


def find_variable_in_trees(variable_name, tracer):
    for tree in tracer.trees:
        try:
            node = find_variable_in_tree_recursive(variable_name, tree)
            if node:
                return node
        except ValueError:
            continue  # Variable not in this tree, try next

    raise ValueError(
        f"Variable '{variable_name}' not found in any simulation tree. "
        f"Make sure you've calculated this variable or a parent variable that depends on it."
    )


def find_variable_in_tree_recursive(variable_name, node):
    if node.name == variable_name:
        return node

    for child in node.children:
        result = find_variable_in_tree_recursive(variable_name, child)
        if result:
            return result

    return None


def branch_chain(sim):
    # The branch names sim reads values under: its own, then each ancestor's.
    names = []
    ancestor = sim
    while ancestor is not None:
        names.append(ancestor.branch_name)
        ancestor = getattr(ancestor, "parent_branch", None)
    return names


def indexed_period(variable, period):
    # The period index_trace lists a calculation of variable over period under.
    # Core keeps one value of an eternal variable, whichever period it was
    # calculated over, so the index lists all its calculations together.
    if variable is not None and variable.definition_period == periods.ETERNITY:
        return periods.period(periods.ETERNITY)
    return periods.period(period)


def index_trace(tracer, variables):
    """Index the trace's calculations by (variable, period, branch name).

    variables gives each variable's definition: the index lists an eternal
    variable's calculations under eternity (see indexed_period).

    A formula that ran shows the variables it read as the node's children and
    the parameters it read as the node's parameters. A read of a variable core
    already calculated leaves a node with neither, and so does a formula that
    read neither (see calculation_again). The index lists the nodes with
    either, in the order core calculated them. Also returns the keys of every
    node.
    """
    calculations, keys = {}, set()
    stack = list(reversed(tracer.trees))
    while stack:
        node = stack.pop()
        period = indexed_period(variables.get(node.name), node.period)
        key = (node.name, period, node.branch_name)
        keys.add(key)
        if node.children or node.parameters:
            calculations.setdefault(key, []).append(node)
        stack.extend(reversed(node.children))
    return calculations, keys


def comparable(values):
    # Enum values by name: a calculation the caller asks for directly decodes
    # them (see Simulation.calculate), and one a formula asks for does not.
    if isinstance(values, EnumArray):
        return values.decode_to_str()
    return np.asarray(values)


def same_values(a, b):
    try:
        return same_array(comparable(a), comparable(b))
    except (TypeError, ValueError):
        return False


def latest_calculation(nodes, value=None):
    # The latest calculation that gave a value, or with value the latest that
    # gave value, or None if none did. A branch keeps the values its parent
    # held when the parent created it, so the parent's latest calculation need
    # not be the one that gave the branch its value.
    for node in reversed(nodes):
        if node.value is not None and (value is None or same_values(node.value, value)):
            return node
    return None


def no_calculation_gave(variable_name, period):
    return ValueError(
        f"The simulation holds values of '{variable_name}' over {period} that "
        f"no calculation in the trace gave and its formula does not give (a "
        f"caller stored them, say), so nothing shows what they read."
    )


def calculation_again(sim, variable_name, period, value=None):
    # variable_name's calculation over period, from running it again, as if sim
    # had run it. None if it does not give value. The trace can show a read of
    # values with no calculation of them over that period:
    # - a formula that reads neither a variable nor a parameter (a constant, a
    #   variable with no formula) leaves the same node as a read of a stored
    #   value;
    # - core keeps one value of a stock under its definition period, so the
    #   calculation that gave it can sit under any period that reads that value;
    # - calculate_add and calculate_divide store their result with no node of
    #   the variable over that period;
    # - the simulation can calculate values before tracing began.
    # Core rejects a formula whose own code references randomness when it builds
    # the variable (check_formula_determinism), though not the helpers a formula
    # calls. Equal values don't show equal reads: what the formula reads can
    # have changed since the calculation that gave them, and a formula can ask
    # what the simulation stores. This run's nodes go to a tracer of its own, on
    # a branch the function removes, so sim keeps its trace and values, apart
    # from what a formula does to its parent or another simulation. The
    # limitations of calculate_dependency_contributions cover all of these. An
    # error the formula raises on this run reaches the caller.
    with branch_without(sim, variable_name, period, trace=True) as branch:
        result = branch.calculate(variable_name, period)
        node = next(node for node in branch.tracer.trees if node.name == variable_name)
    if value is not None and not same_values(result, value):
        return None
    stack = [node]
    while stack:
        current = stack.pop()
        if current.branch_name == branch.branch_name:
            current.branch_name = sim.branch_name
        stack.extend(current.children)
    return node


def find_calculation(variable_name, period, sim, calculations, keys, value=None):
    # The node of variable_name's calculation over period: the latest on the
    # first branch of sim's chain that calculated it, or with value the latest
    # on the first branch of the chain with one that gave value (see
    # latest_calculation). Failing that, the calculation run again, if it gives
    # value (see calculation_again). None if the system neutralizes
    # variable_name: it reads as its default, whatever a calculation of equal
    # values read. An error if the trace shows it but nothing gives value, or
    # if the trace does not show it.
    period = periods.period(period)
    variable = sim.tax_benefit_system.variables[variable_name]
    if variable.is_neutralized:
        return None
    shown = False
    for branch_name in branch_chain(sim):
        key = (variable_name, indexed_period(variable, period), branch_name)
        nodes = calculations.get(key)
        if nodes:
            node = latest_calculation(nodes, value)
            if node is not None:
                return node
        shown = shown or key in keys
    if not shown:
        raise ValueError(
            f"The trace shows no calculation of '{variable_name}' over {period}. "
            f"Calculate it with trace=True."
        )
    node = calculation_again(sim, variable_name, period, value)
    if node is None:
        raise no_calculation_gave(variable_name, period)
    return node


def is_period_wrapper(child, node):
    # A variable calculated over a period other than its definition period (a
    # monthly one summed over a year, or a yearly one divided into a month)
    # has itself as a child on the same branch for each period core
    # calculates it over.
    child_period = periods.period(child.period)
    node_period = periods.period(node.period)
    return (
        child.name == node.name
        and child.branch_name == node.branch_name
        and child_period != node_period
        and (node_period.contains(child_period) or child_period.contains(node_period))
    )


def calculation_read(child, sim, calculations):
    # Finds the calculation that stored the value child read (child has no
    # children and sits on a branch of sim's chain): the latest that gave
    # child's value, on child's branch or the first of its ancestors with one.
    # Failing that, runs the formula again and takes that run if it gives that
    # value (see calculation_again). Raises otherwise.
    period = periods.period(child.period)
    chain = branch_chain(sim)
    for branch_name in chain[chain.index(child.branch_name) :]:
        found = calculations.get((child.name, period, branch_name))
        if found:
            node = latest_calculation(found, child.value)
            if node is not None:
                return node
    node = calculation_again(sim, child.name, period, child.value)
    if node is None:
        raise no_calculation_gave(child.name, period)
    return node


def get_dependency_nodes(node, sim=None, calculations=None):
    # The nodes of what node read directly: what it read is under its period
    # wrappers (see is_period_wrapper). A wrapper that read a value already
    # stored has no children of its own, so calculations (from index_trace)
    # gives the calculation that stored it (see calculation_read). The
    # variable read on another branch is a dependency, and so is the variable
    # read over a period that neither contains its own nor lies within it. A
    # node with no value raised and a formula caught the error, so it gave node
    # nothing.
    nodes = []
    for child in node.children:
        if child.value is None:
            continue
        if is_period_wrapper(child, node):
            if not child.children and calculations is not None:
                child = calculation_read(child, sim, calculations)
            nodes.extend(get_dependency_nodes(child, sim, calculations))
        else:
            nodes.append(child)
    return nodes


def get_variable_dependencies(variable_name, sim, period=None):
    """The variables variable_name reads directly, from sim's trace.

    With period, those its latest calculation over period read, once each
    (get_direct_reads says which calculation, and when it raises); otherwise
    those of the first node of variable_name the trace shows.
    """
    if period is None:
        node = find_variable_in_trees(variable_name, sim.tracer)
        if not node:
            return []
        return [child.name for child in get_dependency_nodes(node)]
    reads = get_direct_reads(variable_name, sim, period)
    return list(dict.fromkeys(name for _, name in reads))


def check_not_input(variable_name, sim, period):
    # A value set as an input reads nothing, and a calculation of it that
    # the trace shows read what gave another value. A neutralized variable
    # reads as its default, whatever the simulation holds.
    variable = sim.tax_benefit_system.variables[variable_name]
    if variable.is_neutralized:
        return
    inputs = sim.get_holder(variable_name).get_input_periods(sim.branch_name)
    for held in definition_periods(variable, [period]):
        if held in inputs:
            raise ValueError(
                f"The simulation holds '{variable_name}' over {held} as an "
                f"input, which reads nothing, so no variable read contributes "
                f"to it."
            )


def reads_of(nodes, sim):
    # The nodes by what they read: a dict from (branch, variable) to a dict from
    # each period read to the nodes of that read, in order. branch is None for
    # sim's branch and its ancestors, whose values sim reads as its own.
    chain = branch_chain(sim)
    reads = {}
    for node in nodes:
        on = None if node.branch_name in chain else node.branch_name
        read = reads.setdefault((on, node.name), {})
        read.setdefault(periods.period(node.period), []).append(node)
    return reads


def get_direct_reads(variable_name, sim, period, value=None):
    """What variable_name, calculated over period, read directly.

    From sim's trace, in the calculation that gave value (see
    latest_calculation): a dict from (branch, variable) to a dict from each
    period read to the nodes of that read, in the order of the first read of
    each variable. branch is None for sim's branch and its ancestors (sim
    reads their values as its own), and otherwise the name of the branch read.
    The last node of a read has the value the recalculations hold (see
    run_unchanged).

    Where no calculation in the trace gave value, or the values a calculation
    of variable_name read from storage, the reads come from running the
    formula again, if it gives them (see calculation_again). A neutralized
    variable reads as its default, so it reads nothing.

    Raises ValueError if sim holds variable_name as an input over one of its
    definition periods within period, which reads nothing, unless the system
    neutralizes it. Also raises if nothing gives those values.
    """
    period = periods.period(period)
    check_not_input(variable_name, sim, period)
    calculations, keys = index_trace(sim.tracer, sim.tax_benefit_system.variables)
    node = find_calculation(variable_name, period, sim, calculations, keys, value)
    if node is None:
        return {}
    return reads_of(get_dependency_nodes(node, sim, calculations), sim)


def value_read(variable, read, period):
    # The value the nodes of read (from get_direct_reads) show variable had
    # over period: a node's own, or that of a period wrapper under it. A stock
    # read over a period whose value is its value over period (see
    # definition_periods) has no node over period.
    for nodes in read.values():
        stack = [nodes[-1]]
        while stack:
            current = stack.pop()
            if periods.period(current.period) == period:
                if current.value is not None:
                    return current.value
                continue
            stack.extend(
                child for child in current.children if is_period_wrapper(child, current)
            )
    if variable.quantity_type == QuantityType.STOCK:
        for read_period, nodes in read.items():
            if nodes[-1].value is not None and definition_periods(
                variable, [read_period]
            ) == [period]:
                return nodes[-1].value
    return None


def definition_periods(variable, read_periods):
    # The definition periods of variable that make up each read period, or
    # that contain it (the year a month of a yearly variable falls in). A
    # stock read over a longer period than its own takes its value in the
    # last.
    unit = variable.definition_period
    result = []
    for read_period in read_periods:
        if unit == periods.ETERNITY:
            covering = [periods.period(periods.ETERNITY)]
        elif unit == read_period.unit:
            # Starting where read_period starts: a year can start in any
            # month (year:2026-07).
            first = read_period.start.period(unit)
            covering = [first.offset(i, unit) for i in range(read_period.size)]
        elif periods.unit_weight(unit) < periods.unit_weight(read_period.unit):
            covering = read_period.get_subperiods(unit)
            if variable.quantity_type == QuantityType.STOCK:
                covering = covering[-1:]
        else:
            covering = [
                subperiod.this_year if unit == periods.YEAR else subperiod.first_month
                for subperiod in read_period.get_subperiods(read_period.unit)
            ]
        result.extend(p for p in covering if p not in result)
    return result


def extract_variables_regex(formula_source):
    # Find all strings in double quotes that look like variable names
    pattern = r'benunit\(\s*["\']([^"\']+)["\']\s*,'
    matches = re.findall(pattern, formula_source)
    return matches


def unused_branch_name(sim, base_name="dependency-contribution"):
    # A name no branch of sim, sim itself or its ancestors uses, so get_branch
    # creates a new branch instead of returning an existing one.
    taken = set(sim.branches) | set(branch_chain(sim))
    name, suffix = base_name, 1
    while name in taken:
        suffix += 1
        name = f"{base_name}-{suffix}"
    return name


def delete_and_hold_the_rest(branch, variable_name, period):
    # Deletes values from a branch of the helper, which must keep every other
    # value it holds. Simulation.delete_arrays can ask the next calculation to
    # drop every calculated value first (_external_input_change_pending), as
    # after it deletes an input. The branch would then calculate the other
    # reads again with the dependency zero. A refresh the simulation already
    # needed stays asked for. A plain policyengine-core simulation asks for
    # none.
    pending = getattr(branch, "_external_input_change_pending", None)
    branch.delete_arrays(variable_name, period)
    if pending is not None:
        branch._external_input_change_pending = pending


@contextmanager
def branch_without(sim, variable_name, period, trace=False):
    # Drop the target and its covering periods so Core recalculates it.
    # Plain Core shares model records. Copy them and discard pension split
    # decisions because zeroing a component can change whether a split applies.
    variable = sim.tax_benefit_system.variables[variable_name]
    branch_name = unused_branch_name(sim)
    branch = sim.get_branch(branch_name, clone_system=True)
    try:
        # Core's Variable.clone shares the lists used by additive formulas.
        for variable_copy in branch.tax_benefit_system.variables.values():
            if isinstance(variable_copy.adds, list):
                variable_copy.adds = variable_copy.adds.copy()
            if isinstance(variable_copy.subtracts, list):
                variable_copy.subtracts = variable_copy.subtracts.copy()
        branch.trace = trace
        copy_model_values(sim, branch)
        branch.__dict__.pop("_state_pension_split_decisions", None)
        for deleted in [period, *definition_periods(variable, [period])]:
            delete_and_hold_the_rest(branch, variable_name, deleted)
        yield branch
    finally:
        sim.branches.pop(branch_name, None)


def overlaps(period, other):
    return period.contains(other) or other.contains(period)


def check_reads_of_itself(variable_name, period, reads):
    # Recalculating variable_name over period replaces its values there, so a
    # read of its own value within period cannot keep the value it read.
    for read_period in reads.get((None, variable_name), {}):
        if overlaps(period, read_period):
            raise ValueError(
                f"'{variable_name}' reads its own value over {read_period}, "
                f"within {period}, and recalculating it over {period} "
                f"replaces that value, so no recalculation can hold what it "
                f"read. Calculate the contributions over each of its "
                f"definition periods instead."
            )


def check_entities_read(sim, variable_name, on, name, read):
    # The recalculation holds a value read on another branch for the branch
    # of that name it makes, so the value needs one entry for each entity in
    # sim. A branch of a subset of households (utils/household_subset.py)
    # holds fewer, and the trace does not show which: the recalculation's
    # subset then holds the households its values select, which zeroing
    # can change.
    if on is None:
        return
    count = sim.get_variable_population(name).count
    for node in (node for nodes in read.values() for node in nodes):
        shape = np.shape(node.value) if node.value is not None else ()
        if shape and shape[0] != count:
            raise ValueError(
                f"'{variable_name}' read '{name}' on branch '{on}', which "
                f"holds {shape[0]} values of it where the simulation holds "
                f"{count}: a branch of a subset of households (see "
                f"utils/household_subset.py). The contributions cannot hold "
                f"what it read there, as the recalculation's subset need not "
                f"hold the same households."
            )


def value_held(sim, on, name, read, held):
    # The value of name over held that variable_name read on branch on (None
    # for sim's branch and its ancestors), with whether sim holds it there:
    # the one sim holds, or else the one the trace shows (or the branch of
    # sim named on holds).
    variable = sim.tax_benefit_system.variables[name]
    if on is None:
        value = sim.get_holder(name).get_array(held, sim.branch_name)
        if value is not None:
            return value, True
    value = value_read(variable, read, held)
    if value is None and on in sim.branches:
        value = sim.branches[on].get_holder(name).get_array(held, on)
    return value, False


def status(sim, name, period):
    # Whether sim holds name's value over period as "supplied", "model" (the
    # model's own, set_model_value) or "calculated", as the helpers in
    # utils/supplied_inputs.py tell it. It answers for every variable, as
    # is_supplied_input does.
    population = sim.get_variable_population(name)
    if _supplied_value(population, name, period) is not None:
        return "supplied"
    if _stored_as_input(population, name, period):
        return "model"
    return "calculated"


def how_held(sim, on, name, period, value):
    # The status of value, the value of name over period read on branch on
    # (None for sim's branch and its ancestors). A branch the recalculation
    # makes in place of one sim no longer holds (a formula drops its branches)
    # holds sim's value, and value is sim's if it is the one sim holds. A value
    # sim does not hold counts as calculated. Where the formula stores the value
    # on that branch itself, the recalculation's formula does so again.
    source = sim.branches.get(on, sim) if on is not None else sim
    holds = source.get_holder(name).get_array(period, source.branch_name)
    if holds is None or not same_values(holds, value):
        return "calculated"
    return status(source, name, period)


class Held(NamedTuple):
    """How a simulation holds a value that a calculation read."""

    value: Any
    status: str
    neutralized: bool
    # Whether the formula stored it again, or deleted it. A neutralized
    # variable reads as its default, whatever is stored.
    stored_again: bool


def held(sim, name, period, since, guessed):
    # A write after "since" can leave our guessed record for a removed
    # branch attached to an equal input. Its status is then unclear.
    holder = sim.get_holder(name)
    neutralized = sim.tax_benefit_system.variables[name].is_neutralized
    stored_on = holder._branch_storing(period, sim.branch_name)
    number, record = None, None
    if stored_on is not None:
        number = holder._stored_sequence_number(period, stored_on)
        key = (name, stored_on, period)
        record = (getattr(sim, "_model_values", None) or {}).get(key)
    stored_again = not neutralized and (number is None or number > since)
    unclear = (
        stored_again
        and record is not None
        and record is guessed.get(key)
        and holder._is_input(period, stored_on)
    )
    return Held(
        value=holder.get_array(period, sim.branch_name),
        status="unclear" if unclear else status(sim, name, period),
        neutralized=neutralized,
        stored_again=stored_again,
    )


def note_simulations(branch, keys, since, guessed):
    # Core rebinds these methods to clones, including branches later removed.
    made = [branch]

    def clone(self, *args, **kwargs):
        new = type(self).clone(self, *args, **kwargs)
        made.append(new)
        return new

    def calculate(self, variable_name, period):
        value = type(self)._calculate(self, variable_name, period)
        on = None if self is branch else self.branch_name
        if self.trace and (on, variable_name, period) in keys:
            # A later deletion can erase evidence of a temporary write.
            node = self.tracer._current_node
            node.read_status = held(self, variable_name, period, since, guessed).status
        return value

    branch._calculate = MethodType(calculate, branch)
    branch.clone = MethodType(clone, branch)
    return made


def note_attempts(tracer):
    # Core runs a calculation again if an input changes while it runs, and the
    # tracer lists what every attempt read under one node. Marks the reads of
    # all attempts but the last as discarded.
    record = tracer.record_formula_run

    def record_formula_run():
        record()
        for node in tracer._current_node.children:
            node.discarded = True

    tracer.record_formula_run = record_formula_run


class Run(NamedTuple):
    """A calculation run again with what it read held."""

    values: Any
    # As get_direct_reads gives them.
    reads: dict
    # By (branch, variable, slot): how each simulation of that branch held the
    # value when the formula ended.
    held: dict
    # The same for the run's own branch, before the formula ran.
    held_before: dict
    # Whether the formula, or one it called, set an input on that branch.
    sets_inputs: bool


def run_again(
    sim, variable_name, period, reads, dependency=None, zeroed=(), map_to=None
):
    # Runs variable_name over period again on a branch that holds every value in
    # reads (from get_direct_reads), with zero in each (branch, variable, slot)
    # in zeroed, all of them dependency's. calculate_with_dependency_zeroed says
    # how it holds them.
    check_reads_of_itself(variable_name, period, reads)
    deletions, inputs, keys = [], [], []
    for (on, name), read in reads.items():
        check_entities_read(sim, variable_name, on, name, read)
        variable = sim.tax_benefit_system.variables[name]
        deletions.extend(
            (name, on, read_period)
            for read_period in read
            if all(
                (on, name, slot) in zeroed
                for slot in definition_periods(variable, [read_period])
            )
        )
        for slot in definition_periods(variable, read):
            keys.append((on, name, slot))
            value, sim_holds = value_held(sim, on, name, read, slot)
            if (on, name, slot) in zeroed:
                deletions.append((name, on, slot))
                zeros = np.zeros(sim.get_variable_population(name).count)
                inputs.append((name, slot, zeros, on, value))
            elif value is None:
                raise ValueError(
                    f"'{name}' over {slot} cannot keep the value "
                    f"'{variable_name}' read: neither the simulation nor "
                    f"its trace holds it."
                )
            elif not sim_holds or name == dependency:
                # Otherwise the new branch reads sim's value as its own.
                inputs.append((name, slot, value, on, value))

    guessed = {}
    with branch_without(sim, variable_name, period, trace=True) as branch:
        if dependency is not None:
            variable = branch.tax_benefit_system.variables[dependency]
            if variable.is_neutralized:
                variable.default_value = 0
        for name, on, deleted in deletions:
            if on is None:
                delete_and_hold_the_rest(branch, name, deleted)
            else:
                branch.get_holder(name).delete_arrays(deleted, on)
        for name, slot, stored, on, value in inputs:
            stored_under = branch.branch_name if on is None else on
            branch.get_holder(name)._set(slot, stored, stored_under, is_input=True)
            was = how_held(sim, on, name, slot, value)
            if was != "supplied":
                record_model_value(
                    branch, name, slot, stored_under, calculated=was == "calculated"
                )
                if on is not None and on not in sim.branches:
                    key = (name, on, slot)
                    guessed[key] = branch._model_values[key]
        since = next_sequence_number()
        held_before = {
            key: held(branch, *key[1:], since, guessed)
            for key in keys
            if key[0] is None
        }
        inputs_set = branch._inputs_set
        made = note_simulations(branch, set(keys), since, guessed)
        note_attempts(branch.tracer)
        try:
            values = branch.calculate(variable_name, period, map_to=map_to)
        except ValueError as error:
            raise ValueError(
                f"Recalculating '{variable_name}' over {period} with "
                f"{what_is_held(dependency)} raised: {error}"
            ) from error
        node = next(node for node in branch.tracer.trees if node.name == variable_name)
        read_again = reads_of(get_dependency_nodes(node), branch)
        chain, held_after = branch_chain(branch), {}
        for simulation in made:
            name = simulation.branch_name
            on = None if name in chain else name
            for key in keys:
                if key[0] == on:
                    held_after.setdefault(key, []).append(
                        held(simulation, *key[1:], since, guessed)
                    )
        sets_inputs = branch._inputs_set != inputs_set
        return Run(values, read_again, held_after, held_before, sets_inputs)


def what_is_held(dependency):
    if dependency is None:
        return "every variable it read held"
    return f"'{dependency}' zero and every other variable it read held"


def is_zero(values):
    values = np.asarray(values)
    return values.dtype.kind not in "biuf" or not np.any(values != 0)


def check_run(sim, variable_name, dependency, zeroed, reads, run, unchanged):
    # Raises unless run read, and left every simulation it made holding, what
    # reads and unchanged (see run_unchanged) show, with zero in each slot in
    # zeroed. A formula can store a value, delete one, or neutralize a variable,
    # on the simulation it runs in or on one it makes. That can replace what the
    # run holds, or change whether it counts as supplied, and the result then
    # says nothing about dependency alone.
    def error(name, over, on, found):
        where = "" if on is None else f" on branch '{on}'"
        return ValueError(
            f"Recalculating '{variable_name}' with {what_is_held(dependency)} is "
            f"not possible: its formula {found} '{name}' over {over}{where}. The "
            f"formula stores or deletes a value, or changes the variables on a "
            f"branch it makes, which replaces the value held there."
        )

    variables = sim.tax_benefit_system.variables
    for (on, name), read in run.reads.items():
        for period, nodes in read.items():
            covering = definition_periods(variables[name], [period])
            zeros = [(on, name, slot) in zeroed for slot in covering]
            if any(zeros) and not all(zeros):
                raise error(name, period, on, "first read only a part of")
            wanted = "zero" if all(zeros) else reads[on, name][period][-1].value
            original = unchanged.reads.get((on, name), {}).get(period, ())
            statuses = {getattr(n, "read_status", None) for n in original}
            for node in nodes:
                status = getattr(node, "read_status", None)
                if status == "unclear" or (statuses and status not in statuses):
                    raise error(name, period, on, "changes the status of")
                if all(zeros):
                    as_wanted = is_zero(node.value)
                else:
                    as_wanted = same_values(node.value, wanted)
                if not as_wanted:
                    found = f"read {node.value}, not {wanted}, for"
                    raise error(name, period, on, found)
    for key, after in run.held.items():
        on, name, slot = key
        expected = unchanged.held.get(key) or [run.held_before[key]]
        for now in after:
            if now.status == "unclear" or not any(
                now[1:] == then[1:]
                and (
                    is_zero(now.value)
                    if key in zeroed
                    else same_values(now.value, then.value)
                )
                for then in expected
            ):
                raise error(name, slot, on, "changes how the simulation holds")


def run_unchanged(sim, variable_name, period, reads, values=None):
    """Run variable_name over period again with every read held and none zero.

    The run shows what the formula itself stores: marginal_tax_rate stores
    higher earnings on a branch. A run with a dependency zero has to store the
    same (see check_run). values are variable_name's, by default those sim
    stores. Raises ValueError unless the run gives them, from the same reads.
    Otherwise the formula takes something from outside reads, such as what the
    simulation has stored, and holding reads does not hold that. Also raises
    if the calculation read two amounts of one variable over one period on one
    branch: it stored one between the reads, say, or made two branches of that
    name, one after the other. A run holds the last.
    """
    run = run_again(sim, variable_name, period, reads)
    if values is None:
        values = sim.get_holder(variable_name).get_array(period, sim.branch_name)
    read, read_again = (
        {(*key, p) for key, read in found.items() for p in read}
        for found in (reads, run.reads)
    )
    if read != read_again:
        names = sorted({name for _, name, _ in read ^ read_again})
        raise ValueError(
            f"'{variable_name}' over {period} does not read {names} the same way "
            f"when it runs again with {what_is_held(None)}, so no recalculation "
            f"shows what one of them contributes."
        )
    for key, read in run.reads.items():
        for read_period, nodes in read.items():
            # What the last attempt read is last in the original too.
            count = sum(not hasattr(node, "discarded") for node in nodes)
            original = reads[key][read_period]
            for node in original[len(original) - count :]:
                if not same_values(node.value, original[-1].value):
                    raise ValueError(
                        f"'{variable_name}' reads {node.value} and then "
                        f"{original[-1].value} for '{key[1]}' over {read_period}, "
                        f"on one branch or on two of one name, and no "
                        f"recalculation can hold both."
                    )
    check_run(sim, variable_name, None, (), reads, run, run)
    if values is not None and not same_values(run.values, values):
        raise ValueError(
            f"'{variable_name}' over {period} is {values}, but {run.values} when "
            f"it runs again with {what_is_held(None)}, so its formula takes "
            f"something else from the simulation, and no recalculation shows "
            f"what one of them contributes."
        )
    return run


def calculated_over(sim, variable_name, period, reads):
    # The period to run variable_name again over. Core keeps one value of an
    # eternal variable, whichever period it was calculated over, so that is the
    # period of the calculation reads came from: a node's parent is the
    # calculation that read it.
    definition_period = sim.tax_benefit_system.variables[
        variable_name
    ].definition_period
    if reads and definition_period == periods.ETERNITY:
        node = next(iter(next(iter(reads.values())).values()))[-1]
        return periods.period(node.parent.period)
    return period


def calculate_with_dependency_zeroed(
    sim, variable_name, dependency, year, map_to=None, reads=None, unchanged=None
):
    """Recalculate variable_name over year with dependency zero.

    What is zero: dependency, over each period and on each branch that
    variable_name read it in the calculation that gave its value, and nowhere
    else. What is held: everything else that calculation read, over the same
    periods and on the same branches, each with the amount it had and the
    status it had (supplied, set by the model with set_model_value, or
    calculated). A zero keeps the status of the value it replaces. If the
    formula, given the zero, reads something that calculation did not (last
    year's amount, say), it gets the value sim gives, as if nothing were zero.
    The function raises ValueError rather than return a result for which any of
    this fails: see below. So the difference from variable_name's value is the
    change from dependency alone. The function returns the recalculated values,
    not that difference.

    reads (by default get_direct_reads(variable_name, sim, year)) gives what
    variable_name read directly, and unchanged a run of variable_name with
    nothing zero (by default run_unchanged's).

    The temporary branch has its own trace, model records and cloned system.
    response_source therefore stops at this branch. The clone copies adds
    and subtracts lists but can still share nested metadata. Formulas must
    not mutate system definitions.

    The function stores the zeros, and a value read the branch does not hold,
    as inputs straight into the branch's holders. Simulation.set_input would
    also drop the values calculated from the value it replaces, and the branch
    would then work those out again with dependency zero. As inputs, they stay
    in a branch a formula creates from it and then sets an input on. A read on
    another branch is stored under that branch's name, so the branch of that
    name the formula creates from the new branch reads it. A neutralized
    dependency reads as its default, whatever a branch stores, so the function
    makes that default zero in the branch's tax-benefit system. A value that sim
    calculated is recorded as a model value that stands for a calculation, so
    supplied_input, is_supplied_input, stored_as_input and
    reads_nonderived_value (utils/supplied_inputs.py) answer as they did in sim.

    Raises ValueError if:

    - variable_name read on a branch of a subset of households
      (utils/household_subset.py), or read its own value within year, or read
      two amounts of one variable over one period on one branch (see
      run_unchanged);
    - running it again with nothing zero reads something else or gives other
      values (see run_unchanged);
    - with dependency zero, it reads something it did not read before, either
      on a branch it makes, or where it also sets an input on the simulation it
      runs in: nothing shows what that would have been;
    - with dependency zero, it reads dependency over a period of which only a
      part is zero (the year, where it read January before);
    - it reads anything but zero for dependency, or anything but the value held
      for another read, or a simulation it ran in or made does not end up
      holding each of them as it does with nothing zero (see check_run), or
      what it stores leaves the record of the value it replaces (see held).
      marginal_tax_rate stores higher earnings on a branch, so its earnings
      there cannot be zero.
    """
    period = periods.period(year)
    if reads is None:
        reads = get_direct_reads(variable_name, sim, period)
    period = calculated_over(sim, variable_name, period, reads)
    if unchanged is None:
        unchanged = run_unchanged(sim, variable_name, period, reads)
    zeroed = {
        (on, name, slot)
        for (on, name), read in reads.items()
        if name == dependency
        for slot in definition_periods(
            sim.tax_benefit_system.variables[name], list(read)
        )
    }
    reads = {key: dict(read) for key, read in reads.items()}
    while True:
        run = run_again(sim, variable_name, period, reads, dependency, zeroed, map_to)
        new = [
            (on, name, read_period)
            for (on, name), read in run.reads.items()
            for read_period in read
            if read_period not in reads.get((on, name), {})
        ]
        if not new:
            check_run(sim, variable_name, dependency, zeroed, reads, run, unchanged)
            return run.values
        for on, name, read_period in new:
            if on is not None or run.sets_inputs:
                where = "" if on is None else f" on branch '{on}'"
                raise ValueError(
                    f"With '{dependency}' zero, '{variable_name}' reads '{name}' "
                    f"over {read_period}{where}, which it did not read before. "
                    f"It reads it on a branch it makes, or sets an input too, so "
                    f"nothing shows the value to hold there."
                )
            with branch_without(sim, variable_name, period, trace=True) as branch:
                branch.calculate(name, read_period)
                nodes = [branch.tracer.trees[-1]]
                reads.setdefault((on, name), {})[read_period] = nodes


def calculate_dependency_contributions(
    sim, variable_name, year, top_n=None, filter=None, map_to=None
):
    """Mean change in variable_name from zeroing each variable it reads directly.

    The variables variable_name reads directly in its calculation over year
    that gave the values sim holds, the periods it reads them over and the
    branches it reads them on, come from sim's trace, so sim needs
    trace=True. For each float one, the function recalculates variable_name
    with that variable zero wherever it read it and every other variable read
    held (see calculate_with_dependency_zeroed). Its contribution is the mean
    of variable_name minus that recalculation, after mapping to map_to and
    selecting filter if given. The function skips a variable whose name
    contains weight. So where a target only adds and subtracts float variables
    it reads, the trace shows those reads and the target's values stay finite,
    the contributions sum to its mean, unless the function skips one or top_n
    drops some. Other variables contribute zero where the target's values stay
    finite, and a calculation that read no variables, or a neutralized
    variable, has no contributions. The function returns a Series of floats,
    largest first. Where there are no contributions, it returns an empty one,
    which create_waterfall_chart and calculate_dependency_contribution_change
    accept. The function first calculates variable_name over year in sim. Like
    any Simulation.calculate, that can store or drop values in sim, and it adds
    to sim's trace. Apart from that, sim's values stay as they were. The
    tax-benefit system needs parameters, as every PE-UK system has: the
    recalculation runs on a branch with a clone of it.

    Where no calculation in the trace gave the values sim holds (a stock over
    a period of another unit, or values calculated before tracing began, say),
    the function runs the formula again and takes what it read there, if it
    gives those values (see calculation_again). An error from that run reaches
    the caller.

    Raises ValueError if sim holds variable_name over year as an input
    (which reads nothing) and the system does not neutralize it, or if neither
    the trace nor the formula gives the values sim holds. Where a float
    dependency needs a recalculation, also raises if the recalculation cannot
    keep that one zero and everything else variable_name read as it was, in
    amount and in status: calculate_with_dependency_zeroed says what it keeps
    and when it raises. marginal_tax_rate raises because it stores higher
    earnings on a branch, and marginal_tax_rate_on_capital_gains because it
    stores higher gains.

    Limitations:

    - What a formula reads from another simulation (sim.baseline, say, or a
      clone it makes with Simulation.clone) isn't in sim's trace, so it gets
      no contribution and the function doesn't hold it. The recalculation
      reads it from that simulation afresh, from the values the formula gives
      it there (relative_income_change sets the earnings it read as inputs on
      a branch of sim.baseline), and that simulation can calculate and trace
      more.
    - A formula that names the branch it makes by the first name free on the
      simulation it runs on (marginal_tax_rate, say) takes another name if sim
      held a branch by that name. The recalculation's branch holds none, so
      the formula reads elsewhere there, and the function raises.
    - A formula that names its own branch dependency-contribution, as the
      function names its branch, can show reads there as reads on sim's own
      branch, or raise core's CycleError if it calculates itself there. No
      PE-UK formula does.
    - Of the calculations that gave the values sim holds, the latest gives
      the reads. Where calculations with other reads gave equal values,
      that need not be the calculation the values came from: a branch keeps
      the values its parent held when the parent made it, and the parent
      can calculate equal values from other reads later. The function raises
      if the formula, run again, does not read what that calculation read: a
      reform can replace it with a constant equal to what it gave, say.
    - The function runs formulas again, on branches of its own. A formula that
      writes to its parent simulation (sim, on those branches) or to an object
      outside the simulation writes there again, so sim can change. PE-UK's
      formulas write to branches they make, not to their parents. What one
      writes to another simulation falls under the first limitation.
    - A formula can refuse the values the recalculation gives it, and the
      function then raises a ValueError with that formula's message and the
      dependency it zeroed, with sim as it was. The recalculation holds every
      other variable read, so state_pension_age, which reads age and
      date_of_birth, gets an age of zero with the date of birth the real age
      gave, and birth_instant (utils/dates.py) rejects them. LHA_category has
      no category for no bedrooms.
      In a simulation built from a dataset, a stored draw
      (utils/stored_draws.py) carried over from an earlier year refuses a zero
      in its place, because no one supplied it.
    - A variable a reform abolishes through gov.abolitions reads as its default,
      also on the recalculation's branch, so the function raises where that
      default isn't zero. PE-UK's own parameters have no such switch.
    - A formula can read a stored value with no calculation, through
      supplied_input or a holder, and the trace shows no such read. That value
      gets no contribution, and the function doesn't hold it. net_income adds
      a supplied adjusted_net_income to Gift Aid and pension relief, so with
      one supplied it shows only those two reads, and the contributions don't
      sum to it.
    - A formula that asks what the simulation stores can take another route
      when it runs again, and the function then raises (see run_unchanged).
      uses_property_allowance compares income tax before the winter fuel
      payment charge until the simulation holds income_tax, so running it again
      reads income_tax where the calculation read the tax before the charge.
    - On a plain policyengine-core simulation, the function can raise for a
      formula that supplies a value on a branch and then removes the branch.
      Core's set_input keeps the record of a model value when it stores an
      equal input. PE-UK's set_input drops the record.
    - A formula that, only with the zero, deletes a value or neutralizes a
      variable on the simulation it runs in, and then reads something for the
      first time, gets the value sim gives for that, not one worked out from
      the change. No PE-UK formula does this.
    - A target with an infinite or NaN value can have contributions that
      aren't finite: subtracting infinity from itself gives NaN, also for a
      variable that otherwise contributes zero. uc_benefit_cap holds infinity
      for an exempt household. Zeroing a variable a formula divides by can
      give infinity or NaN too (equiv_household_net_income divides by
      household_equivalisation_bhc).
    - The function subtracts the target's values, after mapping them to
      map_to, for each variable it doesn't skip. The subtraction raises
      TypeError for bool and enum values, unless an error above comes first.
      Mapping from a person to a group, or between groups, does arithmetic
      on the values first: it turns bools into numbers, which subtract, and
      raises TypeError for enum values.
    """
    original_values = sim.calculate(variable_name, year)

    if map_to is not None:
        source_entity = sim.tax_benefit_system.get_variable(variable_name).entity.key
        original_values_mapped = sim.map_result(
            original_values,
            source_entity,
            map_to,
        )
    else:
        original_values_mapped = original_values

    dependency_contributions = {}
    reads = get_direct_reads(variable_name, sim, year, value=original_values)
    unchanged = None
    for variable in dict.fromkeys(name for _, name in reads):
        if "weight" in variable:
            continue
        value_type = sim.tax_benefit_system.get_variable(variable).value_type
        if value_type == float:
            if unchanged is None:
                period = calculated_over(
                    sim, variable_name, periods.period(year), reads
                )
                unchanged = run_unchanged(
                    sim, variable_name, period, reads, original_values
                )
            new_values_mapped = calculate_with_dependency_zeroed(
                sim,
                variable_name,
                variable,
                year,
                map_to=map_to,
                reads=reads,
                unchanged=unchanged,
            )
        else:
            new_values_mapped = original_values_mapped
        if filter is not None:
            contribution = (
                original_values_mapped[filter] - new_values_mapped[filter]
            ).mean()
        else:
            contribution = (original_values_mapped - new_values_mapped).mean()
        dependency_contributions[variable] = contribution

    if dependency_contributions:
        result = pd.Series(dependency_contributions)
    else:
        # pandas gives a Series built from no values object dtype, and
        # nlargest (top_n, the change table, the charts) rejects that.
        result = pd.Series(dtype=float)

    if top_n is not None:
        # Keep the top N variables by absolute contribution
        result = result.reindex(result.abs().nlargest(top_n).index)

    return result.sort_values(ascending=False)


def calculate_dependency_contribution_change(
    baseline_sim, reform_sim, variable_name, year, reform_year=None, top_n=5
):
    """Each variable's contributions to variable_name in two simulations.

    The function calls calculate_dependency_contributions for baseline_sim
    over year, and for reform_sim over reform_year, or over year where
    reform_year is None. It returns a row for each variable either names,
    with the baseline and reform contributions and the change (reform minus
    baseline). The relative_change column divides that change by the
    baseline's absolute value, or by 1 where the baseline is 0. A variable
    that one simulation doesn't name gets 0 there, and so does a NaN
    contribution (from an infinite target, say). top_n keeps the rows with
    the largest absolute change, and the function sorts the rows by change,
    largest first.
    """
    baseline_dependency = calculate_dependency_contributions(
        baseline_sim, variable_name, year
    )
    reform_dependency = calculate_dependency_contributions(
        reform_sim, variable_name, reform_year or year
    )

    df = pd.DataFrame(
        {
            "baseline": pd.Series(baseline_dependency),
            "reform": pd.Series(reform_dependency),
        }
    ).fillna(0)

    df["change"] = df["reform"] - df["baseline"]
    df["relative_change"] = df["change"] / df["baseline"].abs().replace(0, 1)

    # Keep the top N variables by absolute change
    if top_n is not None:
        df = df.reindex(df["change"].abs().nlargest(top_n).index)

    return df.sort_values(by="change", ascending=False)


def create_waterfall_chart(sim, variable_name, year, top_n=5):
    if not sim.trace:
        raise ValueError(
            "Simulation must have trace enabled to create a waterfall chart."
        )

    df = calculate_dependency_contributions(sim, variable_name, year, top_n=top_n)

    # make a waterfall chart

    fig = go.Figure(
        go.Waterfall(
            name="Waterfall",
            orientation="v",
            measure=["relative"] * len(df),
            x=df.index,
            y=df.values,
            connector={"line": {"color": "rgb(63, 63, 63)", "width": 2}},
            increasing={"marker": {"color": "green"}},
            decreasing={"marker": {"color": "red"}},
            totals={"marker": {"color": "blue"}},
        )
    )
    return format_fig(fig).update_layout(
        title=f"Dependency contributions for {variable_name} in {year}",
    )


def create_waterfall_change_chart(
    sim_1, sim_2, variable_name, year, sim_2_year=None, top_n=5
):
    df = calculate_dependency_contribution_change(
        sim_1, sim_2, variable_name, year, reform_year=sim_2_year, top_n=top_n
    )

    # make a waterfall chart

    fig = go.Figure(
        go.Waterfall(
            name="Waterfall",
            orientation="v",
            measure=["relative"] * len(df),
            x=df.index,
            y=df.change,
            connector={"line": {"color": "rgb(63, 63, 63)", "width": 2}},
            increasing={"marker": {"color": "green"}},
            decreasing={"marker": {"color": "red"}},
            totals={"marker": {"color": "blue"}},
        )
    )
    return format_fig(fig).update_layout(
        title=f"Change in {variable_name} contributions from reform",
    )


def add_fonts():
    fonts = HTML("""
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Roboto+Serif:ital,opsz,wght@0,8..144,100..900;1,8..144,100..900&display=swap" rel="stylesheet">
    <link href="https://fonts.googleapis.com/css2?family=Roboto+Mono:ital,wght@0,100..700;1,100..700&display=swap" rel="stylesheet">
    """)
    return display_html(fonts)


from IPython.core.display import HTML, display_html


def format_fig(fig):
    # PolicyEngine style (roboto mono for numbers, roboto serif for text), dark grey for negative, blue for positive, spacing, etc.

    # Set layout properties for a clean, professional look
    fig.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font_family="Roboto Serif",
        font_size=12,
        margin=dict(l=60, r=60, t=80, b=60),
        title_font_size=16,
        title_font_family="Roboto Serif",
        title_x=0.5,
        title_xanchor="center",
    )

    # Update axes
    fig.update_xaxes(
        title_font_family="Roboto Serif",
        tickfont_family="Roboto Mono",
        showline=True,
        linewidth=1,
        linecolor="lightgray",
    )

    fig.update_yaxes(
        title_font_family="Roboto Serif",
        tickfont_family="Roboto Mono",
        tickformat=",.0f",
        tickprefix="£",
        gridcolor="lightgray",
        showline=True,
        linewidth=1,
        linecolor="lightgray",
    )

    # Update waterfall specific styles
    fig.update_traces(
        increasing=dict(marker=dict(color="#2C6496")),
        decreasing=dict(marker=dict(color="#555555")),
        connector=dict(line=dict(color="rgb(63, 63, 63)", width=1)),
    )

    # Height/width adjustments for better visibility
    fig.update_layout(
        height=600,
        width=800,
        # set font to black
        font_color="black",
    )

    # Add rounded numbers on bars
    for trace in fig.data:
        if isinstance(trace, go.Waterfall):
            trace.texttemplate = "£%{y:,.0f}"
            trace.textposition = "outside"
            trace.hovertemplate = "%{x}: £%{y:,.0f}<extra></extra>"
            # mono font for numbers
            trace.textfont = dict(family="Roboto Mono", size=12, color="black")

    # Add padding round the edges
    fig.update_layout(margin=dict(l=100, r=100, t=100, b=100))

    return fig
