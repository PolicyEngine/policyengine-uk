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

Some formulas ask whether a variable was supplied, and take another route if
it was. The helpers in ``utils.supplied_inputs`` give one answer for the whole
simulation, so ``Simulation._run_formula`` runs such a formula once for each
set of answers the households have (``separate_households``), and gives each
household the rows worked out with its own answers.
"""

import warnings
from contextvars import ContextVar
from dataclasses import dataclass, field

import numpy as np
from policyengine_core.enums import EnumArray
from policyengine_core.errors import CycleError, SpiralError
from policyengine_core.periods import period as period_
from policyengine_core.simulations.simulation import _latest_input_key

from policyengine_uk.utils.input_omissions import _record_omissions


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


@dataclass
class _Answers:
    """What one run of a formula was told about the inputs some households
    were not given: the inputs it asked about, each with the households not
    given it, and those it was told were not supplied."""

    simulation: object
    not_supplied: frozenset = frozenset()
    asked: dict = field(default_factory=dict)


# The run of the formula now being calculated.
_answers = ContextVar("unrelated_input_answers", default=None)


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


def _households_with(simulation, population, rows):
    """The households that any of ``rows`` of ``population`` belong to."""
    households = np.zeros(simulation.populations["household"].count, dtype=bool)
    households[_household_of_rows(simulation, population.entity.key)[rows]] = True
    return households


def record_unrelated_omissions(simulation, builder) -> None:
    """A household omitted an entry only if none of its rows supplied it."""
    if builder.entity_counts.get("households", 0) < 2:
        return
    for name, periods in builder.input_rows.items():
        entity = builder.get_variable_entity(name)
        if all(
            len(rows) == builder.entity_counts[entity.plural]
            for _, rows in periods.values()
        ):
            continue
        holder = simulation.get_holder(name)
        population = holder.population
        omitted = getattr(holder, "_split_omissions", None)
        if omitted is None:
            omitted = _record_omissions(population, builder, name)
        if not omitted:
            continue
        homes = _household_of_rows(simulation, population.entity.key)
        stored = set(holder.get_input_periods("default"))
        kept = {}
        for slot, missing in omitted.items():
            if slot[1] not in stored:
                continue
            absent = (homes >= 0) & ~np.isin(homes, homes[~missing])
            if absent.any():
                kept[slot] = absent
        if kept:
            setattr(holder, ATTRIBUTE, kept)
            simulation._has_unrelated_omissions = True


def omissions_by_id(simulation, year) -> dict:
    """For each input of ``year`` a situation gave some households only, the
    identifiers of the people or groups in the others: what a simulation
    built from the situation's snapshot (``Simulation.dataset``) needs to
    work their rows out, as this one does."""
    slot = "default", period_(year)
    result = {}
    for population in simulation.populations.values():
        rows = {
            name: getattr(holder, ATTRIBUTE)[slot]
            for name, holder in population._holders.items()
            if slot in (getattr(holder, ATTRIBUTE, None) or {})
        }
        if rows:
            ids = simulation.calculate(f"{population.entity.key}_id", year)
            result.update({name: np.asarray(ids)[rows[name]] for name in rows})
    return result


def record_omissions_by_id(simulation, omissions, year) -> None:
    """Record ``omissions_by_id`` in a simulation built from the snapshot, for
    every year its loader projected the inputs to."""
    for name, missing in (omissions or {}).items():
        holder = simulation.get_holder(name)
        entity = holder.population.entity.key
        rows = np.isin(np.asarray(simulation.calculate(f"{entity}_id", year)), missing)
        kept = {("default", when): rows for when in holder.get_input_periods("default")}
        if rows.any() and kept:
            setattr(holder, ATTRIBUTE, kept)
            simulation._has_unrelated_omissions = True


def forget_omission(holder, branch_name, period) -> None:
    """An array stored for a slot covers every row, so forget its omissions."""
    omissions = getattr(holder, ATTRIBUTE, None)
    if omissions and (branch_name, period) in omissions:
        setattr(
            holder,
            ATTRIBUTE,
            {k: v for k, v in omissions.items() if k != (branch_name, period)},
        )


def rewrite_input(simulation, name, period, value) -> None:
    """Store ``value`` for an input the model restates from the entry, such as
    at a scenario's rates. It is still only the entry of the households that
    gave it, so the others are still worked out."""
    holder = simulation.get_holder(name)
    slot = simulation.branch_name, period_(period)
    # A branch reads the entry, and so the record, of the one it was made from.
    missing = unrelated_rows(holder, slot[1], simulation.branch_name)
    simulation.set_input(name, period, value)
    if missing is not None:
        current = getattr(holder, ATTRIBUTE, None) or {}
        setattr(holder, ATTRIBUTE, {**current, slot: missing})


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


def _earlier_inputs(simulation, variable, period) -> list:
    """The inputs core could take a value for ``period`` from where it has
    none of its own, each with whether it would grow it by the variable's
    index: first those it would grow, then those it would carry over
    unchanged, in each case the one it would choose first."""
    unit = variable.definition_period
    inputs = [
        source
        for source in simulation.get_holder(variable.name).get_input_periods(
            simulation.branch_name
        )
        if source != period
    ]

    def latest_first(sources, grown):
        ordered = sorted(
            sources, key=lambda source: _latest_input_key(source, unit), reverse=True
        )
        return [(source, grown) for source in ordered]

    result = []
    if variable.uprating is not None:
        earlier = [s for s in inputs if s.unit == unit and s.start < period.start]
        result += latest_first(earlier, True)
    if simulation._carries_over(variable):
        result += latest_first([s for s in inputs if s.start <= period.start], False)
    return result


def carries_filled_rows(simulation, variable, holder, period) -> bool:
    """Whether a period with nothing stored takes its value from an earlier
    input that some households were not given."""
    if variable.get_formula(period) or variable.adds or variable.subtracts:
        return False
    sources = _earlier_inputs(simulation, variable, period)
    return bool(sources) and (
        unrelated_rows(holder, sources[0][0], simulation.branch_name) is not None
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
        _warn_circle(variable, "calculated for the others, so they keep the default")
        return None
    finally:
        _filling.reset(token)


def _value_without_input(simulation, variable, holder, period):
    """The variable's value for ``period`` as if no input were stored for the
    period: its formula, or else an earlier input grown by its index or
    carried over, as core does. None where it would be the default."""
    applies = None
    if variable.defined_for is not None:
        applies = (
            simulation.calculate(
                variable.defined_for, period, map_to=variable.entity.key
            )
            > 0
        )
        missing = unrelated_rows(holder, period, simulation.branch_name)
        if not (applies if missing is None else applies & missing).any():
            # As core, don't run a formula that applies to nobody it is for.
            return None
    try:
        simulation._check_for_cycle(variable.name, period)
        value = simulation._run_formula(variable, holder.population, period)
    except SpiralError:
        # As core does: a variable that looks back through itself without
        # finding an input is its default.
        return None
    if value is None:
        return None
    value = simulation._cast_formula_result(value, variable)
    if applies is not None:
        value = _choose(applies, value, holder.default_array())
    return value


def _carried(simulation, variable, holder, period):
    """Each household's own latest earlier input, grown or carried into
    ``period``, with the default where it has none. None if no one has one.

    Reads the inputs themselves: going back through ``calculate`` a year at a
    time would end in core's spiral check after ten."""
    value = holder.default_array()
    waiting = np.ones(holder.population.count, dtype=bool)
    for source, grown in _earlier_inputs(simulation, variable, period):
        missing = unrelated_rows(holder, source, simulation.branch_name)
        given = waiting if missing is None else waiting & ~missing
        if given.any():
            amount = holder.get_array(source, simulation.branch_name)
            if grown:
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


def entered_in_period(population, name, period):
    """Whether this formula's households entered the exact period."""
    holder = population.get_holder(name)
    periods = holder.get_input_periods(population.simulation.branch_name)
    return period in periods and not told_not_supplied(population, name, period)


def periods_told_of(population, variable_name, periods) -> list:
    """``periods``, those a formula read from the variable's holder, without
    the ones the households it is worked out for were given nothing for."""
    return [
        period
        for period in periods
        if not told_not_supplied(population, variable_name, period)
    ]


def told_not_supplied(population, variable_name, period) -> bool:
    """Whether the formula now running is worked out for households that were
    not given ``variable_name`` for ``period``. Notes that it asked."""
    answers = _answers.get()
    if answers is None or answers.simulation is not population.simulation:
        return False
    if variable_name in OWN_RECORD:
        return False
    holder = population.get_holder(variable_name)
    missing = unrelated_rows(holder, period, population.simulation.branch_name)
    if missing is None:
        return False
    key = (variable_name, period)
    if key not in answers.asked:
        answers.asked[key] = _households_with(
            population.simulation, population, missing
        )
    return key in answers.not_supplied


def start_run(simulation, not_supplied=()):
    """Note what the next run of a formula asks. Returns the notes, and the
    token for ``finish_run``, which must follow the run."""
    answers = _Answers(simulation, frozenset(not_supplied))
    return answers, _answers.set(answers)


def answers_when_filling(simulation, variable_name, period):
    """What to tell the first run of a formula. Where it works out the rows of
    households ``variable_name`` was not given for, that the variable was not
    supplied: a formula that carries its own latest earlier input would
    otherwise go back a year at a time through years they were not given."""
    filling = simulation.__dict__.get("_filling_unrelated_rows")
    if not filling or (variable_name, period) not in filling:
        return ()
    holder = simulation.get_holder(variable_name)
    return [(variable_name, slot[1]) for slot in getattr(holder, ATTRIBUTE, None) or ()]


def households_being_filled(simulation, variable_name, period):
    """The households whose rows a run of the formula fills in, or None where
    the run is an ordinary calculation."""
    filling = simulation.__dict__.get("_filling_unrelated_rows")
    if not filling or (variable_name, period) not in filling:
        return None
    holder = simulation.get_holder(variable_name)
    missing = unrelated_rows(holder, period, simulation.branch_name)
    if missing is None:
        return None
    return _households_with(simulation, holder.population, missing)


def finish_run(token) -> None:
    _answers.reset(token)


def households_told_so(simulation, answers, needed=None):
    """The households, of those in ``needed`` where it is given, that were
    given exactly the inputs a run of a formula was told were supplied, among
    those it asked about."""
    told = np.ones(simulation.populations["household"].count, dtype=bool)
    for key, missing in answers.asked.items():
        told &= missing == (key in answers.not_supplied)
    return told if needed is None else told & needed


def separate_households(simulation, variable, period, first, answers, run, needed=None):
    """``first``, the result of the variable's formula, with the rows of each
    household that was not given an input the formula asked about replaced by
    those of a run that is told so. ``run`` runs the formula again. Only the
    households in ``needed`` matter, where it is given.

    ``Simulation._run_formula`` makes the first run itself: a call between
    the two would add to the depth of every formula's stack."""
    asked = dict(answers.asked)
    rows = _household_of_rows(simulation, variable.entity.key)
    done = households_told_so(simulation, answers)
    if needed is not None:
        done |= ~needed
    if done.all():
        return first
    result = _formula_value(simulation, variable, period, first)
    while not done.all():
        household = int(np.argmin(done))
        answers, token = start_run(
            simulation,
            [key for key, missing in asked.items() if missing[household]],
        )
        try:
            value = run()
        except CycleError:
            # The households that would be told the same keep the first result.
            _warn_circle(variable, "calculated separately for the others")
            same = ~done
            for missing in asked.values():
                same &= missing == missing[household]
            done |= same
            continue
        finally:
            finish_run(token)
        asked.update(answers.asked)
        # These rows are right for the households with the same answers to
        # everything this run asked. If it asked about something else this
        # household was not given, none match yet, and the next run knows.
        same = ~done
        for key, missing in answers.asked.items():
            same &= missing == (key in answers.not_supplied)
        if same.any():
            value = _formula_value(simulation, variable, period, value)
            result = _choose((rows >= 0) & same[rows], value, result)
            done |= same
    return result


def _formula_value(simulation, variable, period, value):
    """What a run of the variable's formula gives. Where that is nothing, core
    goes on to an earlier input or the default, so this does too, reading
    each household's own."""
    if value is None:
        value = carried_apart(simulation, variable, period)
        if value is None:
            value = simulation.get_holder(variable.name).default_array()
    return simulation._cast_formula_result(value, variable)


def carried_apart(simulation, variable, period):
    """``_carried`` for a variable whose formula gives nothing for ``period``
    and that a situation gave some households only; None for any other."""
    holder = simulation.get_holder(variable.name)
    if not has_omissions(holder):
        return None
    # Which other periods hold inputs decides this, so an input set for any
    # of them can change it.
    simulation._record_derived(variable.name)
    return _carried(simulation, variable, holder, period)


def _warn_circle(variable, what):
    warnings.warn(
        f"{variable.name} depends on an input entered for some households and "
        f"not others, and could not be {what}: that needs a value that itself "
        "needs it. Their results can differ from a simulation of their own.",
        UserWarning,
        stacklevel=3,
    )
