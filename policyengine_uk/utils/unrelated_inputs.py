"""Inputs a situation gives to some households and not to others.

policyengine-core stores an input as one array for the whole population. When
a situation gives a variable to one household, core's builder fills the other
households' rows with the variable's default, and the engine then reads that
array instead of the variable's formula. So an unrelated household would lose
its calculated value: its 17-year-old would stop being a student, say, because
someone in another household was given ``current_education``.

``record_unrelated_omissions`` records, for each input a situation gives, the
rows of the households that were given nothing for it.
``Simulation._calculate`` works those rows out as if the input had not been
entered (``value_without_input``) and keeps the entered values for the rest.
Within a household that was given the input, anyone left out still gets the
default, as they would if the household were simulated alone.

The record sits on each holder, by branch and period, as the State Pension
split's does (``utils.state_pension.record_split_omissions``). Clones and
branches share it until one stores an input for the slot
(``Simulation._record_input``): an array set directly covers every row.
"""

import warnings
from contextvars import ContextVar

import numpy as np
from policyengine_core.enums import EnumArray
from policyengine_core.errors import CycleError, SpiralError
from policyengine_core.periods import period as period_
from policyengine_core.simulations.simulation import _latest_input_key

ATTRIBUTE = "_unrelated_omissions"

# The State Pension split settles its inputs person by person, from its own
# record (``utils.state_pension.split_amount_rows``).
OWN_RECORD = frozenset(
    {
        "state_pension_addon_weekly_base",
        "state_pension_flat_share",
        "state_pension_split_type",
    }
)

# Whether a calculation is already working out rows an input was not given for.
_filling = ContextVar("filling_unrelated_rows", default=False)


def _household_of_rows(simulation, entity_key):
    """The household each row of an entity belongs to; -1 for an empty group."""
    households = np.asarray(simulation.populations["household"].members_entity_id)
    if entity_key == "person":
        return households
    population = simulation.populations[entity_key]
    if entity_key == "household":
        return np.arange(population.count)
    result = np.full(population.count, -1)
    result[np.asarray(population.members_entity_id)] = households
    return result


def _given_rows(simulation, situation, builder, entity):
    """For each variable of ``entity`` in the situation, the periods it is
    given for and the rows given a value for each."""
    given = {}
    instances = situation.get(entity.plural) or {}
    for row, inputs in enumerate(instances.values()):
        for name, values in inputs.items():
            if name not in builder.input_buffer:
                # The entity's members, or a variable given only as None.
                continue
            if not isinstance(values, dict):
                values = {builder.default_period: values}
            for when, value in values.items():
                if value is not None:
                    rows = given.setdefault(name, {}).setdefault(period_(when), set())
                    rows.add(row)
    for group in builder.axes:
        for axis in group:
            if axis["name"] in builder.input_buffer:
                variable = simulation.tax_benefit_system.get_variable(axis["name"])
                if variable.entity.key != entity.key:
                    continue
                when = period_(axis.get("period") or builder.default_period)
                rows = given.setdefault(axis["name"], {}).setdefault(when, set())
                rows.add(axis.get("index", 0))
    return given


def _stored_in(when, stored, holder) -> bool:
    """Whether an input given for ``when`` is stored in the slot ``stored``:
    its own, the year core reads a month as, or one of the shorter periods core
    spreads it over. A period that
    only overlaps the slot is stored elsewhere."""
    if holder._storage_period(when) == stored or when.unit == "eternity":
        return True
    if stored.unit == "eternity":
        return False
    if when.unit != stored.unit and when.start == stored.start:
        # Core stores a month given for a yearly variable as the year from
        # that month.
        return True
    return when.start <= stored.start and stored.stop <= when.stop


def same_spelling(situation):
    """``situation`` with each period written one way. Core's builder keeps an
    array for each spelling of a year, such as ``2026`` and
    ``month:2026-01:12``, and lets the last replace the others."""

    def rewritten(values):
        if not isinstance(values, dict):
            return values
        try:
            return {str(period_(when)): value for when, value in values.items()}
        except (ValueError, TypeError):
            # Core reports the period it can't read.
            return values

    result = dict(situation)
    for plural in ("people", "benunits", "households"):
        instances = situation.get(plural)
        if not isinstance(instances, dict):
            continue
        result[plural] = {
            key: {name: rewritten(values) for name, values in inputs.items()}
            if isinstance(inputs, dict)
            else inputs
            for key, inputs in instances.items()
        }
    return result


def record_unrelated_omissions(simulation, situation, builder) -> None:
    """Record the rows of the households a situation gives no value for each
    input it gives another household."""
    if simulation.populations["household"].count < 2:
        return
    people = len(situation.get("people") or ())
    cells = simulation.populations["person"].count // people if people else 1
    for population in simulation.populations.values():
        entity = population.entity
        given = _given_rows(simulation, situation, builder, entity)
        if not given:
            continue
        household = _household_of_rows(simulation, entity.key)
        for name, periods in given.items():
            if name in OWN_RECORD:
                continue
            holder = population.get_holder(name)
            omissions = {}
            for stored in holder.get_input_periods("default"):
                # The situation's own groups come first, then any core adds
                # for people it lists in none.
                rows = np.zeros(population.count // cells, dtype=bool)
                for when, indices in periods.items():
                    if _stored_in(when, stored, holder):
                        rows[list(indices)] = True
                # Each axis cell repeats the prototype in row order.
                rows = np.tile(rows, cells)
                # A group without members belongs to no household.
                missing = ~np.isin(household, household[rows]) & (household >= 0)
                if missing.any() and not missing.all():
                    omissions["default", stored] = missing
            if omissions:
                setattr(holder, ATTRIBUTE, omissions)


def forget_omission(holder, branch_name, period) -> None:
    """An array stored for a slot covers every row, so forget its omissions."""
    omissions = getattr(holder, ATTRIBUTE, None)
    if omissions and (branch_name, period) in omissions:
        setattr(
            holder,
            ATTRIBUTE,
            {k: v for k, v in omissions.items() if k != (branch_name, period)},
        )


def before_move(simulation, donor, target):
    """What a move of ``donor``'s values to ``target`` would lose: the rows
    the donor was not given for, and what the target already holds there."""
    holder = simulation.get_variable_population(donor)._holders.get(donor)
    omissions = dict(getattr(holder, ATTRIBUTE, None) or {})
    if not omissions or simulation.branch_name != "default":
        return {}
    recipient = simulation.get_holder(target)
    inputs = set(recipient.get_input_periods("default"))
    entered = getattr(recipient, ATTRIBUTE, None) or {}
    kept = {}
    for (branch, period), missing in omissions.items():
        earlier = None
        if period in inputs:
            earlier = np.array(recipient.get_array(period, "default"))
        kept[period] = missing, earlier, entered.get((branch, period))
    return kept


def after_move(simulation, target, kept) -> None:
    """Restore what ``before_move`` kept. The write covered the whole array,
    so without this a household given the target itself would lose it."""
    if not kept:
        return
    holder = simulation.get_holder(target)
    held = set(holder.get_input_periods("default"))
    omissions = {}
    for period, (missing, earlier, earlier_missing) in kept.items():
        if period not in held or holder.population.count != len(missing):
            continue
        if earlier is not None:
            moved = np.asarray(holder.get_array(period, "default"))
            merged = np.where(missing, earlier, moved)
            if not np.array_equal(merged, moved):
                simulation.set_input(target, period, merged)
            missing = (
                missing & earlier_missing
                if earlier_missing is not None
                else np.zeros_like(missing)
            )
        if missing.any():
            omissions["default", period] = missing
    if omissions:
        current = getattr(holder, ATTRIBUTE, None) or {}
        setattr(holder, ATTRIBUTE, {**current, **omissions})


def unrelated_rows(holder, period, branch_name):
    """The rows of the households given no value for the input the engine
    reads for ``period`` on ``branch_name``, or None if there are none."""
    omissions = getattr(holder, ATTRIBUTE, None)
    if not omissions:
        return None
    return omissions.get((holder._branch_storing(period, branch_name), period))


def people_not_given(simulation, variable_name, period):
    """The people in households a situation gave no value for the input the
    engine reads, or None if it covers everyone."""
    holder = simulation.get_holder(variable_name)
    missing = unrelated_rows(holder, period, simulation.branch_name)
    if missing is None:
        return None
    rows = _household_of_rows(simulation, holder.population.entity.key)
    households = np.zeros(simulation.populations["household"].count, dtype=bool)
    households[rows[missing]] = True
    return households[_household_of_rows(simulation, "person")]


def has_omissions(holder) -> bool:
    return bool(getattr(holder, ATTRIBUTE, None))


def _carried_from(simulation, variable, period) -> list:
    """The earlier inputs core could grow or carry into ``period``, the one it
    would choose first."""
    if variable.uprating is None and not simulation._carries_over(variable):
        return []
    holder = simulation.get_holder(variable.name)
    return sorted(
        (
            source
            for source in holder.get_input_periods(simulation.branch_name)
            if source.unit == variable.definition_period and source.start < period.start
        ),
        key=lambda source: _latest_input_key(source, variable.definition_period),
        reverse=True,
    )


def carries_filled_rows(simulation, variable, holder, period) -> bool:
    """Whether a period with nothing stored takes its value from an earlier
    input that some households were not given."""
    if variable.get_formula(period) or variable.adds or variable.subtracts:
        return False
    sources = _carried_from(simulation, variable, period)
    return bool(sources) and (
        unrelated_rows(holder, sources[0], simulation.branch_name) is not None
    )


def value_without_input(simulation, variable, holder, period):
    """``_value_without_input``, or None, leaving the default in place, where
    working it out needs a value that itself needs the variable. A formula can
    read an entered amount to avoid such a circle."""
    if _filling.get():
        # The outermost answers, so that nothing calculated on the way to a
        # circle is kept.
        return _value_without_input(simulation, variable, holder, period)
    token = _filling.set(True)
    try:
        return _value_without_input(simulation, variable, holder, period)
    except CycleError:
        warnings.warn(
            f"{variable.name} was entered for some households and not others, "
            f"and could not be calculated for the others for {period}. They "
            "keep its default, so their results can differ from a simulation "
            "of their own.",
            UserWarning,
            stacklevel=2,
        )
        return None
    finally:
        _filling.reset(token)


def _value_without_input(simulation, variable, holder, period):
    """The variable's value for ``period`` as if no input were stored for the
    period: its formula, or else an earlier input grown by its index or
    carried over, as core does. None where it would be the default."""
    try:
        simulation._check_for_cycle(variable.name, period)
        value = simulation._run_formula(variable, holder.population, period)
    except SpiralError:
        # As core does: a variable that looks back through itself without
        # finding an input is its default.
        return None
    if value is None:
        # Which other periods hold inputs decides this, so an input set for
        # any of them can change it.
        simulation._record_derived(variable.name)
        value = _carried(simulation, variable, holder, period)
        if value is None:
            return None
    value = simulation._cast_formula_result(value, variable)
    if variable.defined_for is not None:
        applies = simulation.calculate(
            variable.defined_for, period, map_to=variable.entity.key
        )
        value = _choose(applies > 0, value, holder.default_array())
    return value


def _carried(simulation, variable, holder, period):
    """Each household's own latest earlier input, grown or carried into
    ``period``, with the default where it has none. None if no one has one.

    Reads the inputs themselves: going back through ``calculate`` a year at a
    time would end in core's spiral check after ten."""
    value = holder.default_array()
    waiting = np.ones(holder.population.count, dtype=bool)
    for source in _carried_from(simulation, variable, period):
        missing = unrelated_rows(holder, source, simulation.branch_name)
        given = waiting if missing is None else waiting & ~missing
        if given.any():
            amount = holder.get_array(source, simulation.branch_name)
            if variable.uprating is not None:
                amount = amount * simulation._index_growth(
                    variable.uprating, source, period
                )
            value = _choose(given, amount, value)
            waiting = waiting & ~given
        if not waiting.any():
            break
    return None if waiting.all() else value


def _choose(condition, first, second):
    if isinstance(first, EnumArray):
        return EnumArray(
            np.where(condition, np.asarray(first), np.asarray(second)),
            first.possible_values,
        )
    return np.where(condition, first, second).astype(first.dtype)


def fill_rows(missing, value, stored):
    """``value`` in the rows given nothing, and the stored input elsewhere."""
    return _choose(missing, value, stored)
