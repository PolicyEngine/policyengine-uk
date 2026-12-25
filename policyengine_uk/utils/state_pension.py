import copy
import warnings
from pathlib import Path
from traceback import walk_tb
from typing import NamedTuple, Tuple

import numpy as np
from policyengine_core.errors import ParameterNotFoundError
from policyengine_core.periods import key_period_size, period as period_

from policyengine_uk.model_api import WEEKS_IN_YEAR
from policyengine_uk.utils.household_subset import WHOLE_POPULATION
from policyengine_uk.utils.supplied_inputs import (
    _visible_branch_names,
    reads_nonderived_value,
    redefines,
    supplied_input,
)
from policyengine_uk.variables.gov.dwp.state_pension_age_addition import (
    state_pension_data_year,
)

FLAT_SHARE = "state_pension_flat_share"
ADDON_WEEKLY_BASE = "state_pension_addon_weekly_base"
SPLIT_TYPE = "state_pension_split_type"
SPLIT_INPUTS = (FLAT_SHARE, ADDON_WEEKLY_BASE, SPLIT_TYPE)
# The components state_pension_component returns, by index.
COMPONENTS = (
    "basic_state_pension",
    "new_state_pension",
    "additional_state_pension",
)
# Whether a supplied split gives the components.
USES_SPLIT = "state_pension_uses_split"
# What the split rests on that the model works out from a person's report, age
# and sex. An export with calculated values holds these too.
SPLIT_GROUNDS = (
    "state_pension_reported_excluding_age_addition",
    "state_pension_type",
    "is_SP_age",
    "months_since_state_pension_age",
    "state_pension_age",
)
# An exported component counts as the split's own if it is within a penny a year
# of what the split gives now. Exports are rounded: to 32 bits, or to whole
# pennies if someone saved them that way. A real edit or reform moves more.
SAME_AMOUNT = 0.01
# Only for cache invalidation. The decision itself compares values.
SPLIT_CACHE_INPUTS = frozenset(
    {
        *COMPONENTS,
        *SPLIT_INPUTS,
        "state_pension_use_assessed_category_d",
        "state_pension_reported",
        "state_pension_reported_excluding_age_addition",
        "state_pension_type",
        "is_SP_age",
        "months_since_state_pension_age",
        "state_pension_age",
        "is_male",
        "age",
        "date_of_birth",
        "months_since_last_birthday",
        "gender",
        "person_id",
        "person_weight",
        "household_weight",
    }
)
BASIC, NEW, ADDITIONAL = range(len(COMPONENTS))
FLOAT32 = np.finfo(np.float32)
# The flat-rate leaf under gov.dwp.state_pension for each paid type, in the
# order of the flat components (BASIC, NEW).
RATE_LEAVES = (("BASIC", "basic_state_pension"), ("NEW", "new_state_pension"))


def current_law_state_pension():
    """Current-law State Pension parameters (#2122).

    The processed parameters a current-law simulation has, without any
    reform, scenario modifier or override of this simulation's parameters.
    They are there while a reformed simulation is built, before its
    current-law baseline simulation is attached.
    """
    from policyengine_uk.tax_benefit_system import processed_parameters

    return processed_parameters().gov.dwp.state_pension


def _full_rate(rates, leaf, when):
    """The full weekly rate of a type's pension."""
    return _known(
        getattr(rates, leaf).amount, f"gov.dwp.state_pension.{leaf}.amount", when
    )


def _known(parameter, name, when):
    """A parameter's value, or the error core raises for a missing parameter.

    Before its first value a parameter gives None, and arithmetic with that
    raises an error that doesn't say what is missing.
    """
    value = parameter(when)
    if value is None:
        raise ParameterNotFoundError(name, str(period_(when).start))
    return value


def raised_by_the_model(error) -> bool:
    """Whether one of the model's own variables, not a reform's formula, raised
    an error: whether the last code to run outside core is the model's."""
    package = Path(__file__).parents[1]
    files = [Path(f.f_code.co_filename) for f, _ in walk_tb(error.__traceback__)]
    last = [file for file in files if "policyengine_core" not in file.parts][-1]
    return any(last.is_relative_to(package / part) for part in ("variables", "utils"))


def predates_a_pension_parameter(person, period) -> bool:
    """Whether a year, or the data year its pension is worked out from, is
    before the first full rate of either pension or the first CPI index."""
    parameters = person.simulation.tax_benefit_system.parameters
    for year in (period, period_(state_pension_data_year(person, period))):
        gov = parameters(year).gov
        if not (
            hasattr(gov.dwp.state_pension.basic_state_pension, "amount")
            and hasattr(gov.dwp.state_pension.new_state_pension, "amount")
            and hasattr(gov.economic_assumptions.indices, "september_cpi_uprating")
        ):
            return True
    return False


def rate_by_type(pension_type, rates, year):
    """Each person's full weekly rate for their type in a year; zero for NONE.

    Reads a type's rate only when someone has that type, so a year before the
    new State Pension needs no new State Pension rate.
    """
    rate = np.zeros(len(pension_type))
    for kind, leaf in RATE_LEAVES:
        has_type = pension_type == pension_type.possible_values[kind]
        if has_type.any():
            rate = np.where(has_type, _full_rate(rates, leaf, year), rate)
    return rate


def _component_classes():
    """The model's own definitions of the components, in COMPONENTS order.

    Imported when called, since their modules import this one.
    """
    from policyengine_uk.variables.gov.dwp.additional_state_pension import (
        additional_state_pension,
    )
    from policyengine_uk.variables.gov.dwp.basic_state_pension import (
        basic_state_pension,
    )
    from policyengine_uk.variables.gov.dwp.new_state_pension import (
        new_state_pension,
    )

    return basic_state_pension, new_state_pension, additional_state_pension


def components_redefined(person, period) -> bool:
    """Whether a reform redefines (``redefines``) or abolishes a component."""
    return any(
        _abolished(person.simulation, variable_class.__name__, period)
        or redefines(person, variable_class, period)
        for variable_class in _component_classes()
    )


def _abolished(simulation, name, period) -> bool:
    """Core's own test for ``gov.abolitions`` (``Simulation.calculate``): a
    reform may supply the node, and without it nothing is abolished. Core
    then returns nil for the variable before it reads a formula or a stored
    value."""
    try:
        return bool(
            simulation.tax_benefit_system.parameters(period).gov.abolitions[name]
        )
    except Exception:
        return False


def record_split_omissions(person, situation, builder):
    """Keep the row information lost when Core fills other people with zero."""
    people = situation.get("people", {})
    if len(people) < 2:
        return
    for name in (FLAT_SHARE, ADDON_WEEKLY_BASE):
        if name not in builder.input_buffer:
            continue
        supplied = {}
        for row, (person_id, inputs) in enumerate(people.items()):
            values = inputs.get(name, {})
            if not isinstance(values, dict):
                values = {builder.default_period: values}
            for when, value in values.items():
                if value is not None:
                    # Core's add_variable_value reads the original key and
                    # writes the normalised key. A spelling such as
                    # month:2024-01:12 replaces the whole array for 2024,
                    # so earlier people's amounts for that year are lost.
                    key = str(period_(when))
                    if str(when) != key and supplied.get(key, set()) - {row}:
                        raise ValueError(
                            f"{name} for {person_id} is given for {when}, "
                            f"which is stored as {key}. Core then discards "
                            f"the amounts earlier people gave for {key}. "
                            f"Give every person's {name} for {key} in the "
                            "same form."
                        )
                    rows = supplied.get(str(when), set())
                    rows.add(row)
                    supplied[key] = rows
        for group in builder.axes:
            for axis in group:
                if axis["name"] == name:
                    when = axis.get("period") or builder.default_period
                    supplied.setdefault(str(when), set()).add(axis.get("index", 0))

        # Core's finalize_variables_init sorts the buffered periods with
        # key_period_size: by unit, then by the size as text.
        # A year replaces its own array, including any explicit zeros.
        holder = person.get_holder(name)
        stores = {}
        periods = map(period_, builder.input_buffer[name])
        for when in sorted(periods, key=key_period_size):
            rows = supplied[str(when)]
            if when.unit == "year":
                stores[holder._storage_period(when)] = rows
                continue
            # set_input_dispatch_by_period fills only empty years and
            # carries an existing year's array forward into later gaps.
            start = when.start
            end = start.offset(when.size, when.unit)
            while start < end:
                annual = holder._storage_period(start.period("year"))
                rows = stores.setdefault(annual, rows)
                start = start.offset(1, "year")

        # Each axis cell repeats the prototype in row order. Core's expanded
        # IDs can collide, for example p in cell 10 and p1 in cell 0.
        omitted = {}
        for when, rows in stores.items():
            if len(rows) < len(people):
                missing = np.ones(len(people), dtype=bool)
                missing[list(rows)] = False
                omitted["default", when] = np.tile(missing, person.count // len(people))
        if omitted:
            holder._split_omissions = omitted


def split_amount_rows(person, name, period, value):
    """Rows supplied by the visible store, including explicit zeros."""
    if value is None:
        return np.zeros(person.count, dtype=bool)
    holder = person.get_holder(name)
    omitted = getattr(holder, "_split_omissions", None)
    if omitted:
        # Use the same store as supplied_input. A cache on the child does
        # not replace an input inherited from its parent.
        simulation = person.simulation
        for branch in _visible_branch_names(simulation):
            if (
                name,
                branch,
                period,
            ) in simulation._user_input_keys and holder._stores_user_input(
                period, branch
            ):
                missing = omitted.get((branch, period))
                if missing is not None:
                    return ~missing
                break
    return np.ones(person.count, dtype=bool)


def supplied_split_input(person, name, period):
    """Read an exact-year split input only if Core can use it that year."""
    value = supplied_input(person, name, period)
    if value is not None and _abolished(person.simulation, name, period):
        return None
    return value


def has_reformed_pension_type(simulation):
    """A cached split can depend on arbitrary inputs under a type reform."""
    if not getattr(simulation, "_state_pension_split_decisions", None):
        return False
    from policyengine_uk.variables.gov.dwp.state_pension_type import state_pension_type

    return any(
        redefines(simulation.persons, state_pension_type, period)
        for period in simulation.get_holder("state_pension_type").get_known_periods()
    )


def components_follow_formulas(person, period) -> bool:
    """Whether Core works out basic, new and additional State Pension for
    the period from the model's own formulas.

    A supplied split keeps the State Pension a report gives only if Core sums
    the three components the split gives. Core reads any value stored for
    the period that it did not calculate in place of a formula: an input, the
    model's own value (``set_model_value``), or a value ``put_in_cache``
    stored without ``derived=True``. A reform can also give a component
    another definition (``redefines``). Then all three take the cap
    split for the period, as they did before the split inputs existed. So do
    they where a reform abolishes a component (``gov.abolitions``), since
    Core then pays nil for it whatever its formula gives.

    The split cache-reset contract covers all three split inputs,
    ``state_pension_reported``, the choice of an assessed Category D award
    (``state_pension_use_assessed_category_d``), the type and age inputs and
    the three components.
    After a calculation, call ``simulation.reset_calculations()`` after any
    raw holder write (``put_in_cache`` or the holder's own ``set_input``) or
    deletion of those values before calculating again. The check sees
    changes only when a formula rechecks the split. For example, if all
    three components are cached, gross State Pension can skip that check.
    Public ``Simulation.delete_arrays`` schedules a refresh for the next
    outermost calculation and refuses another calculation within the same call.
    """
    simulation = person.simulation
    for variable_class in _component_classes():
        name = variable_class.__name__
        if _abolished(simulation, name, period):
            return False
        if redefines(person, variable_class, period):
            return False
        holder = simulation.get_holder(name)
        if reads_nonderived_value(holder, period, simulation.branch_name):
            return False
    return True


class _Report(NamedTuple):
    data_year: int
    reported: np.ndarray  # the data-year report excluding the age addition
    weekly: np.ndarray  # the same, per week
    pension_type: np.ndarray  # in the period


def _report(person, period, type_year=None, *, applies=None) -> _Report:
    """The data-year report, read as zero on rows ``applies`` leaves out."""
    data_year = state_pension_data_year(person, period)
    reported = person("state_pension_reported_excluding_age_addition", data_year)
    if applies is not None:
        reported = np.where(applies, reported, np.zeros_like(reported))
    pension_type = person(
        "state_pension_type", period if type_year is None else type_year
    )
    # A tiny report can underflow; the checks of a supplied split come later
    # and must not be pre-empted by NumPy's error settings.
    with np.errstate(all="ignore"):
        weekly = reported / WEEKS_IN_YEAR
    return _Report(data_year, reported, weekly, pension_type)


def _cap_share(weekly, rate):
    """The share of a full rate that the weekly report covers, capped at one.

    ``rate`` is a scalar, so the float32 report keeps a float32 quotient, as
    it did before the split inputs existed.
    """
    return np.divide(
        np.minimum(weekly, rate),
        rate,
        out=np.zeros_like(weekly, dtype=float),
        where=rate > 0,
    )


def _uprating(parameters, period, data_year):
    """September CPI from the data year to the period: one for the data year
    itself, and the index's ratio for any other period, including a year that
    starts in the data year on another day."""
    if period == period_(data_year):
        return 1.0
    september_cpi = parameters.gov.economic_assumptions.indices.september_cpi_uprating
    name = "gov.economic_assumptions.indices.september_cpi_uprating"
    return _known(september_cpi, name, period) / _known(september_cpi, name, data_year)


def _cap_component(person, period, parameters, report, component):
    """One component of the cap split of the data-year report.

    A flat part pays the period's full rate in the share of the data year's
    legislated full rate that the report covers, and reads only its own
    type's rates. The additional part is the report above that full rate,
    uprated by September CPI from the data year, from State Pension age. Each
    part reads a type's rates only when someone has the type.
    """
    data_year, _, weekly, pension_type = report
    types = pension_type.possible_values
    if component == ADDITIONAL:
        cap = rate_by_type(pension_type, current_law_state_pension(), data_year)
        amount = np.where(pension_type != types.NONE, np.maximum(weekly - cap, 0), 0)
        return (
            person("is_SP_age", period)
            * amount
            * _uprating(parameters, period, data_year)
            * WEEKS_IN_YEAR
        )
    kind, leaf = RATE_LEAVES[component]
    has_type = pension_type == types[kind]
    if not has_type.any():
        return np.zeros(len(weekly))
    share = _cap_share(weekly, _full_rate(current_law_state_pension(), leaf, data_year))
    rate = _full_rate(parameters.gov.dwp.state_pension, leaf, period)
    return np.where(has_type, share * rate, 0) * WEEKS_IN_YEAR


def state_pension_cap_components(person, period, parameters):
    """basic, new and additional State Pension under the cap split."""
    report = _report(person, period)
    return tuple(
        np.asarray(
            _cap_component(person, period, parameters, report, component),
            dtype=np.float32,
        )
        for component in range(len(COMPONENTS))
    )


def data_year_cap_split(person, period) -> Tuple[np.ndarray, np.ndarray]:
    """The cap split of the data-year report for the data-year type.

    The share of the legislated full rate that the weekly report covers,
    capped at one, and the weekly amount above that rate: the defaults of
    the split inputs.
    """
    data_year, _, weekly, pension_type = _report(
        person, period, type_year=state_pension_data_year(person, period)
    )
    rates = current_law_state_pension()
    share = np.zeros(len(weekly))
    for kind, leaf in RATE_LEAVES:
        has_type = pension_type == pension_type.possible_values[kind]
        if has_type.any():
            rate = _full_rate(rates, leaf, data_year)
            share = np.where(has_type, _cap_share(weekly, rate), share)
    cap = rate_by_type(pension_type, rates, data_year)
    return share, np.maximum(weekly - cap, 0)


def state_pension_split_input(person, period, name):
    """Preserve direct reads of projected inputs without copying their stores."""
    data_year = state_pension_data_year(person, period)
    if period.start.year > data_year:
        supplied = supplied_split_input(person, name, period_(data_year))
        if supplied is not None:
            return supplied
    share, addon = data_year_cap_split(person, period)
    return share if name == FLAT_SHARE else addon


def _rounding_tolerance(amount):
    """Allow for float32 storage of the report, share and weekly amount."""
    return 2 * np.maximum(FLOAT32.eps * amount, FLOAT32.smallest_subnormal)


def _check_split_inputs(data_year, reported, stored_none, share, addon, raw):
    """Reject impossible amounts even on rows that have changed type.

    The age-addition formula floors the net report at zero, so check the
    original report as well. Do all weekly arithmetic in float64.
    """
    with np.errstate(all="ignore"):
        weekly = reported.astype(float) / WEEKS_IN_YEAR
        tolerance = _rounding_tolerance(weekly)
        checks = (
            ("state_pension_reported", ~np.isfinite(raw), "must be a finite number"),
            (
                "state_pension_reported",
                raw < -tolerance * WEEKS_IN_YEAR,
                "must be non-negative",
            ),
            (
                "state_pension_reported_excluding_age_addition",
                ~np.isfinite(reported),
                "must be a finite number",
            ),
            (
                "state_pension_reported_excluding_age_addition",
                weekly < -tolerance,
                "must be non-negative",
            ),
            (FLAT_SHARE, ~np.isfinite(share), "must be a finite number"),
            (ADDON_WEEKLY_BASE, ~np.isfinite(addon), "must be a finite number"),
            (
                FLAT_SHARE,
                (share < 0) | (share > 1),
                "must be between zero and one, capped at one",
            ),
            (
                FLAT_SHARE,
                stored_none & (share != 0),
                "must be zero for a stored NONE type",
            ),
            (ADDON_WEEKLY_BASE, addon < -tolerance, "must be non-negative"),
        )
    invalid = np.logical_or.reduce([bad for _, bad, _ in checks])
    if invalid.any():
        row = np.flatnonzero(invalid)[0]
        variable, _, reason = next(check for check in checks if check[1][row])
        raise ValueError(f"{variable} at row {row} in {data_year} {reason}.")
    return weekly, tolerance


def _split_component(person, period, parameters, report, share, addon, component):
    """One component under a supplied split, for every row.

    A flat part pays the period's full rate in the supplied share; the
    additional part is the supplied add-on, uprated by September CPI from
    the data year, from State Pension age. An add-on within rounding
    tolerance below zero counts as zero.
    """
    data_year, _, weekly, pension_type = report
    types = pension_type.possible_values
    if component == ADDITIONAL:
        eligible = person("is_SP_age", period) & (pension_type != types.NONE)
        return (
            eligible
            * np.maximum(addon, 0)
            * _uprating(parameters, period, data_year)
            * WEEKS_IN_YEAR
        )
    kind, leaf = RATE_LEAVES[component]
    has_type = pension_type == types[kind]
    if not has_type.any():
        return np.zeros(len(weekly))
    rate = _full_rate(parameters.gov.dwp.state_pension, leaf, period)
    return np.where(has_type, share * rate, 0) * WEEKS_IN_YEAR


def _fit_addon_to_total(flat, target, preferred):
    """A float32 add-on that brings a float32 flat part exactly to a total.

    Returns the flat part, the add-on, and where their float32 sum equals the
    total exactly. Where ``preferred`` already brings the flat part to the
    total, the add-on is ``preferred``: the cap split's own pair, supplied
    back, gives the cap split's components. The flat part is lowered to the
    total where it exceeds it.
    Where it lies halfway between two steps of the total, round-half-to-even
    can rule out every add-on, so it is lowered by one of its own float32
    steps, far below a penny, and the add-on fitted again.
    """
    flat = np.minimum(flat, target)
    addon = np.zeros_like(target)
    exact = np.zeros(np.shape(target), dtype=bool)
    for _ in range(4):
        candidate = np.where(
            flat + preferred == target,
            preferred,
            np.maximum(target - flat, np.float32(0)),
        )
        for _ in range(4):
            total = flat + candidate
            low, high = total < target, total > target
            # Stepping away from an exact zero can raise under strict underflow.
            np.nextafter(candidate, np.float32(np.inf), out=candidate, where=low)
            np.nextafter(candidate, np.float32(0), out=candidate, where=high)
        hit = ~exact & (flat + candidate == target)
        addon = np.where(hit, candidate, addon)
        exact = exact | hit
        if exact.all():
            break
        flat = np.where(exact, flat, np.nextafter(flat, np.float32(0)))
    return flat, addon, exact


def _data_year_components(person, period, parameters, report, share, addon, uses):
    """All three components in the data year under a supplied split.

    Where the period's full rate is the legislated one, the add-on is the
    rest of the cap split's total, fitted so the float32 total equals it
    exactly (``_fit_addon_to_total``); State Pension, and so every data-year
    result that reads it, then does not move. A total no float32 add-on
    reaches keeps the cap split. Where a reform sets another full rate for
    the data year, the supplied split pays it as in any other year.
    """
    cap = [
        np.asarray(
            _cap_component(person, period, parameters, report, component),
            dtype=np.float32,
        )
        for component in range(len(COMPONENTS))
    ]
    split = [
        np.asarray(
            _split_component(
                person, period, parameters, report, share, addon, component
            ),
            dtype=np.float32,
        )
        for component in range(len(COMPONENTS))
    ]
    pension_type = report.pension_type
    rate = rate_by_type(pension_type, parameters.gov.dwp.state_pension, period)
    legislated = rate == rate_by_type(
        pension_type, current_law_state_pension(), report.data_year
    )
    flat, fitted, exact = _fit_addon_to_total(
        split[BASIC] + split[NEW],
        cap[BASIC] + cap[NEW] + cap[ADDITIONAL],
        cap[ADDITIONAL],
    )
    refit = uses & legislated
    is_basic = pension_type == pension_type.possible_values.BASIC
    split[BASIC] = np.where(refit & is_basic, flat, split[BASIC])
    split[NEW] = np.where(refit & ~is_basic, flat, split[NEW])
    split[ADDITIONAL] = np.where(refit, fitted, split[ADDITIONAL])
    uses = uses & (exact | ~refit)
    return tuple(
        np.where(uses, part, cap_part).astype(np.float32)
        for part, cap_part in zip(split, cap)
    )


class StatePensionSplitIgnoredWarning(UserWarning):
    """A supplied State Pension split could not be used."""


def _warn_split_ignored(person, data_year, reason, message):
    simulation = person.simulation
    warned = getattr(simulation, "_state_pension_split_ignored_warned", frozenset())
    key = (reason, data_year)
    if key in warned:
        return
    warnings.warn(
        f"The State Pension split supplied for {data_year} is ignored: {message}. "
        "The model splits the affected reports at the legislated full rate.",
        StatePensionSplitIgnoredWarning,
        stacklevel=3,
    )
    # An error filter must raise on every attempt.
    simulation._state_pension_split_ignored_warned = warned | {key}


def _same_person_ids(left, right) -> bool:
    if left.shape != right.shape:
        return False
    if left.dtype == right.dtype and left.dtype.kind != "O":
        return np.array_equal(left, right, equal_nan=left.dtype.kind == "f")
    # Mixed dtypes must not promote uint64 and int64 (or integers and
    # floats) to float64. Compare their scalar values without promotion.
    for a, b in zip(left.tolist(), right.tolist()):
        if isinstance(a, np.generic):
            a = a.item()
        if isinstance(b, np.generic):
            b = b.item()
        if a != b and not (
            isinstance(a, float) and isinstance(b, float) and a != a and b != b
        ):
            return False
    return True


def _split_decision_views(simulation):
    """The current view and each source view, indexed by the kept rows."""
    view = getattr(simulation, WHOLE_POPULATION, None)
    positions = None
    while view is not None:
        yield view, positions
        source, by_entity = view
        kept = by_entity["person"]
        positions = kept if positions is None else kept[positions]
        view = getattr(source, WHOLE_POPULATION, None)
    yield None, positions


def _restrict_split_decision(decision, positions):
    if positions is None or isinstance(decision, str):
        return decision
    _, packed = decision
    # np.packbits stores the first row in the most significant bit.
    kept_bytes = np.frombuffer(packed, dtype=np.uint8)[positions // 8]
    uses = (kept_bytes >> (7 - positions % 8)) & 1
    if not uses.any():
        return "no eligible rows"
    return uses.size, np.packbits(uses).tobytes()


def _record_split_decision(simulation, period, decision) -> None:
    """Compare with the decisions inherited alongside this branch's cache."""
    ids = simulation.populations["person"].ids
    people = ids if isinstance(ids, np.ndarray) else np.fromiter(ids, dtype=object)
    by_population = getattr(simulation, "_state_pension_split_decisions", {})
    # Core's holder stores by the serialized period, including when different
    # start days can read the same stored annual entry.
    key = str(period)
    current = (simulation.branch_name, key)
    visible = [(name, key) for name in _visible_branch_names(simulation)]
    slot = len(by_population)
    decisions = {}
    snapshot = None
    for view, positions in _split_decision_views(simulation):
        for index, (recorded_view, recorded_ids, recorded) in by_population.items():
            if recorded_view is not view:
                continue
            if positions is None:
                matching_ids = recorded_ids
            elif positions.size and positions[-1] >= recorded_ids.size:
                continue
            else:
                matching_ids = recorded_ids[positions]
            if not _same_person_ids(matching_ids, people):
                continue
            for visible_key in visible:
                previous = recorded.get(visible_key)
                if previous is not None and (
                    _restrict_split_decision(previous, positions) != decision
                ):
                    raise RuntimeError(
                        f"The State Pension split cache-reset contract was violated "
                        f"for {period}. Split applicability changed after a calculation. "
                        "Call simulation.reset_calculations() before calculating again."
                    )
            if positions is None:
                slot, snapshot, decisions = index, recorded_ids, recorded

    if current not in decisions:
        if snapshot is None:
            snapshot = people.copy()
            snapshot.setflags(write=False)
        # Core clones simulation attributes shallowly. Use only the clone's
        # inherited records and replace both mappings when adding to them.
        simulation._state_pension_split_decisions = {
            **by_population,
            slot: (
                getattr(simulation, WHOLE_POPULATION, None),
                snapshot,
                {**decisions, current: decision},
            ),
        }


def _split_in_use(person, period, *, applies=None):
    """Use only a split fitted to this person's live type and net report.

    ``applies`` marks the people whose State Pension comes from the report;
    None means everyone. An assessed award replaces the report and its split
    for the others, so their values are neither checked nor used.
    """
    data_year = state_pension_data_year(person, period)
    data_period = period_(data_year)
    share = supplied_split_input(person, FLAT_SHARE, data_period)
    addon = supplied_split_input(person, ADDON_WEEKLY_BASE, data_period)
    if share is None and addon is None:
        return None, None

    simulation = person.simulation
    stored = supplied_split_input(person, SPLIT_TYPE, data_period)
    fitted = "NOT_SUPPLIED" if stored is None else stored.decode_to_str()
    if applies is not None:
        share, addon = (
            None if value is None else np.where(applies, value, 0)
            for value in (share, addon)
        )
        fitted = np.where(applies, fitted, "NOT_SUPPLIED")
    if not components_follow_formulas(person, period):
        _record_split_decision(simulation, period, "component")
        # An empty NOT_SUPPLIED pair has no split to ignore. Incomplete
        # inputs still warn here, without validating an overridden split.
        if (
            share is None
            or addon is None
            or np.any(fitted != "NOT_SUPPLIED")
            or np.any(share)
            or np.any(addon)
        ):
            _warn_split_ignored(
                person,
                data_year,
                "component",
                f"a component is stored for {period}, redefined or abolished",
            )
        return None, None
    has_share = split_amount_rows(person, FLAT_SHARE, data_period, share)
    has_addon = split_amount_rows(person, ADDON_WEEKLY_BASE, data_period, addon)
    if applies is not None:
        has_share, has_addon = has_share & applies, has_addon & applies
    incomplete = np.flatnonzero(has_share != has_addon)
    if incomplete.size:
        row = incomplete[0]
        missing, given = (
            (FLAT_SHARE, ADDON_WEEKLY_BASE)
            if not has_share[row]
            else (ADDON_WEEKLY_BASE, FLAT_SHARE)
        )
        raise ValueError(
            f"{missing} must be supplied for {data_year} with {given} (missing from row {row})."
        )
    if not has_share.any():
        return None, None

    report = _report(person, period, applies=applies)
    raw = person("state_pension_reported", data_year)
    if applies is not None:
        raw = np.where(applies, raw, 0)
    share, addon = np.asarray(share, dtype=float), np.asarray(addon, dtype=float)
    weekly, tolerance = _check_split_inputs(
        data_year, report.reported, fitted == "NONE", share, addon, raw
    )
    data_type = person("state_pension_type", data_year)
    kind = data_type.decode_to_str()
    matches = has_share & (fitted != "NOT_SUPPLIED") & (kind == fitted)
    rate = rate_by_type(data_type, current_law_state_pension(), data_year)
    fits = np.abs(share * rate + addon - weekly) <= tolerance

    present = has_share & ((fitted != "NOT_SUPPLIED") | (share != 0) | (addon != 0))
    changed = np.count_nonzero((raw > 0) & present & ~matches)
    misfit = np.count_nonzero((raw > 0) & matches & ~fits)
    if changed or misfit:
        _warn_split_ignored(
            person,
            data_year,
            "fit",
            f"{changed} type mismatch{'es' if changed != 1 else ''} and "
            f"{misfit} split{'s that do' if misfit != 1 else ' that does'} "
            "not add up among positive reports",
        )

    uses = (
        matches
        & fits
        & (kind != "NONE")
        & (report.pension_type.decode_to_str() == kind)
        & person("is_SP_age", data_year)
    )
    if not uses.any():
        _record_split_decision(simulation, period, "no eligible rows")
        return None, report
    _record_split_decision(simulation, period, (uses.size, np.packbits(uses).tobytes()))
    # Rejected add-ons can overflow float32 even though they are finite.
    return (np.where(uses, share, 0), np.where(uses, addon, 0), uses), report


def state_pension_split_applies(person, period, *, applies=None) -> np.ndarray:
    """Where a supplied split gives basic, new and additional State Pension
    for the period, among the people ``applies`` marks (``_split_in_use``)."""
    split, _ = _split_in_use(person, period, applies=applies)
    if split is None:
        return np.zeros(person.count, dtype=bool)
    return split[2]


def overlap_cap_split(person, period):
    """Whose overlap uses the cap split in place of the components, and the cap
    split's three components for them (None if there is nobody).

    They are the people whose components a supplied split gives. After a reload
    of an export with calculated values the components are supplied, which sets
    the split aside, and the exported ``state_pension_uses_split`` says who had
    them from it. That holds for a person only while the components are still
    what the split gives under the current policy. Once someone has replaced
    one, or a reform gives another amount, the components decide, as they do for
    any supplied component.
    """
    assessed = person("state_pension_use_assessed_category_d", period)
    nobody = np.zeros_like(assessed), None
    if np.all(assessed):
        return nobody
    simulation = person.simulation
    exported = reads_nonderived_value(
        simulation.get_holder(USES_SPLIT), period, simulation.branch_name
    )
    if not exported or components_follow_formulas(person, period):
        uses = state_pension_split_applies(person, period, applies=~assessed)
        if not uses.any():
            return nobody
        parameters = simulation.tax_benefit_system.parameters
        return uses, state_pension_cap_components(person, period, parameters)

    waiting = person(USES_SPLIT, period) & ~assessed
    if not waiting.any() or components_redefined(person, period):
        return nobody
    uses = np.zeros_like(waiting)
    cap = [np.zeros(person.count, dtype=np.float32) for _ in COMPONENTS]
    for year in _split_years(person, period):
        try:
            same, amounts = _components_match_split(person, period, year)
        except Exception:
            # With components supplied, nothing needs the split. So an input that
            # is no longer valid, or a year that the model lacks parameters for,
            # is no error here: the split just can't confirm the components.
            continue
        same = same & waiting
        cap = [np.where(same, new, old) for new, old in zip(amounts, cap)]
        uses, waiting = uses | same, waiting & ~same
        if not waiting.any():
            break
    return (uses, tuple(cap)) if uses.any() else nobody


def _split_years(person, period) -> list:
    """The years whose supplied split can lie behind exported components.

    That is the data year. But a simulation loaded from a dictionary takes the
    dictionary's earliest year as the data year, which can be before the year
    that the split and the report were supplied for.
    """
    data_year = state_pension_data_year(person, period)
    known = getattr(person.simulation.dataset, "datasets", None) or ()
    others = [
        year
        for year in sorted(known)
        if year != data_year
        and supplied_split_input(person, SPLIT_TYPE, period_(year)) is not None
    ]
    return [data_year, *others]


def _components_match_split(person, period, year):
    """Whether each person's components are the ones that the split supplied for
    ``year`` gives under the current policy, and the cap split's components.

    The model works them out on a copy without the stored components and without
    what the split rests on. The stored values of the latter have to agree with
    the copy's too: a new report, age or State Pension age leaves the exported
    components as they were, and they are then no longer the split's.
    """
    simulation = person.simulation
    copied = simulation.clone(clone_tax_benefit_system=False)
    # Formulas read each other's values undecoded, which core knows from the
    # calculations in progress.
    copied.tracer = simulation.tracer
    copied.__dict__.pop("_state_pension_split_decisions", None)
    if year != state_pension_data_year(person, period):
        dataset = copied.dataset = copy.copy(simulation.dataset)
        dataset.datasets = {
            when: data for when, data in dataset.datasets.items() if when >= year
        }
    for name in (*COMPONENTS, USES_SPLIT, *SPLIT_GROUNDS):
        copied.delete_arrays(name)
    people = copied.persons
    data_period = period_(year)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", StatePensionSplitIgnoredWarning)
        same = np.array(people(USES_SPLIT, period))
    compared = [(name, period) for name in COMPONENTS]
    compared += [(name, data_period) for name in SPLIT_GROUNDS]
    compared += [(name, period) for name in SPLIT_GROUNDS[1:]]
    for name, when in compared:
        same &= _same_amount(person(name, when), people(name, when))
    parameters = simulation.tax_benefit_system.parameters
    return same, state_pension_cap_components(people, period, parameters)


def _same_amount(held, worked_out) -> np.ndarray:
    """Whether two stored values are within ``SAME_AMOUNT``, allowing for the
    32-bit step that a difference of exactly a penny can be out by."""
    held, worked_out = (
        np.asarray(values).astype(np.float32) for values in (held, worked_out)
    )
    with np.errstate(all="ignore"):
        step = np.spacing(np.maximum(np.abs(held), np.abs(worked_out)))
        gap = np.abs(held.astype(float) - worked_out.astype(float))
        return gap <= SAME_AMOUNT + step


def state_pension_component(person, period, parameters, component, *, applies=None):
    """basic (BASIC), new (NEW) or additional (ADDITIONAL) State Pension.

    The cap split gives it, except where a supplied split applies
    (``_split_in_use``). Outside the data year each component is worked out
    on its own, reading only what it needs; for the data year itself all
    three are fitted together (``_data_year_components``). People outside
    ``applies`` get zero.
    """
    split, report = _split_in_use(person, period, applies=applies)
    if report is None:
        report = _report(person, period, applies=applies)
    if split is None:
        return _cap_component(person, period, parameters, report, component)
    share, addon, uses = split
    if period == period_(report.data_year):
        return _data_year_components(
            person, period, parameters, report, share, addon, uses
        )[component]
    return np.where(
        uses,
        _split_component(person, period, parameters, report, share, addon, component),
        _cap_component(person, period, parameters, report, component),
    )
