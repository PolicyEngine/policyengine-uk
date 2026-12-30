import warnings
from typing import NamedTuple, Tuple

import numpy as np
from policyengine_core.holders.helpers import PERIOD_HANDLERS, get_stored_input
from policyengine_core.holders.holder import _selected_input_period
from policyengine_core.periods import key_period_size, period as period_
from policyengine_core.simulations._builder_mixed_inputs import (
    _positions_by_periods,
    _rows_by_period,
)

from policyengine_uk.model_api import WEEKS_IN_YEAR
from policyengine_uk.utils.household_subset import WHOLE_POPULATION
from policyengine_uk.utils.supplied_inputs import (
    _visible_branch_names,
    reads_nonderived_value,
    redefines,
    stored_as_input,
    supplied_input,
    supplied_input_periods,
)
from policyengine_uk.variables.gov.dwp.state_pension_age_addition import (
    state_pension_data_year,
)

SEPTEMBER_STATUS = "is_before_first_september_following_16th_birthday"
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
# Only for cache invalidation. The decision itself compares values.
SPLIT_CACHE_INPUTS = frozenset(
    {
        *COMPONENTS,
        *SPLIT_INPUTS,
        "state_pension_increase_in_payment",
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
FIRST_SEPTEMBER_CPI_YEAR = 2010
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


def rate_by_type(pension_type, rates, year):
    """Each person's full weekly rate for their type in a year; zero for NONE.

    Reads a type's rate only when someone has that type, so a year before the
    new State Pension needs no new State Pension rate.
    """
    rate = np.zeros(len(pension_type))
    for kind, leaf in RATE_LEAVES:
        has_type = pension_type == pension_type.possible_values[kind]
        if has_type.any():
            rate = np.where(has_type, getattr(rates, leaf).amount(year), rate)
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


def record_split_omissions(person, situation, builder, *, extra_names=()):
    """Keep the row information lost when Core fills omitted amounts with zero."""
    from policyengine_uk.utils.statutory_parental_pay import WEEKS

    week_inputs = [name for names in WEEKS.values() for name in names]
    _record_omissions(
        person,
        situation.get("people", {}),
        builder,
        (
            FLAT_SHARE,
            ADDON_WEEKLY_BASE,
            "state_pension_reported",
            SEPTEMBER_STATUS,
            *week_inputs,
            *extra_names,
        ),
    )
    family_inputs = ("benunit_rent", "is_couple", "relation_type")
    if any(name in builder.input_buffer for name in family_inputs):
        _record_omissions(
            person.simulation.populations["benunit"],
            situation.get("benunits", {}),
            builder,
            family_inputs,
        )


def _record_omissions(population, entities, builder, names):
    if len(entities) < 2:
        return
    # UC childcare also needs to distinguish an explicit false from an
    # omitted value. Record the same row information without changing the
    # September input for any other benefit.
    for name in names:
        if name not in builder.input_buffer:
            continue
        # Core reads every way of writing a period as the same one, so
        # month:2024-01:12 adds to the amounts others gave for 2024.
        supplied = {}
        for row, inputs in enumerate(entities.values()):
            values = inputs.get(name, {})
            if not isinstance(values, dict):
                values = {builder.default_period: values}
            for when, value in values.items():
                if value is not None:
                    key = str(period_(when))
                    supplied.setdefault(key, set()).add(row)
        for group in builder.axes:
            for axis in group:
                if axis["name"] == name:
                    when = str(period_(axis.get("period") or builder.default_period))
                    supplied.setdefault(when, set()).add(axis.get("index") or 0)

        # Core's finalize_variables_init sorts the buffered periods with
        # key_period_size: by unit, then by the size as text.
        holder = population.get_holder(name)
        periods = sorted(map(period_, builder.input_buffer[name]), key=key_period_size)
        own = _rows_set_by_group(population, holder, builder, periods)
        omitted = {}
        if own is not None:
            for when, rows in own.items():
                if not rows.all():
                    omitted["default", when] = ~rows
        else:
            # Each axis cell repeats the prototype in row order. Core's
            # expanded IDs can collide, for example p in cell 10 and p1 in
            # cell 0.
            for when, rows in _stored_rows(holder, periods, supplied).items():
                if len(rows) < len(entities):
                    missing = np.ones(len(entities), dtype=bool)
                    missing[list(rows)] = False
                    omitted["default", when] = np.tile(
                        missing, population.count // len(entities)
                    )
        if omitted:
            holder._split_omissions = omitted
            if name == SEPTEMBER_STATUS:
                # A later full array replaces every row, even explicit zeros.
                holder._september_inputs = {
                    (branch, when): get_stored_input(holder, when, branch)
                    for branch, when in omitted
                }


def _stored_rows(holder, periods, supplied):
    """The rows each stored year holds, where Core sets every row together.

    A year replaces its own array, including any explicit zeros.
    """
    stores = {}
    for when in periods:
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
    return stores


def _rows_set_by_group(person, holder, builder, periods):
    """The rows that hold a value of their own in each stored year, where
    people gave the variable for different periods.

    From policyengine-core 3.49.44 (policyengine-core#875), Core sets each
    group of people who gave the same periods as if the group were alone, and
    takes only the group's rows from what that stored. Returns None where
    Core sets every row together instead: everyone gave the same periods, or
    only single years, Core has no note of who gave each value, or the
    variable is neutralized.
    """
    variable = holder.variable
    if holder.simulation is None or variable.is_neutralized:
        return None
    if all(
        (when.unit, when.size) == (variable.definition_period, 1) for when in periods
    ):
        return None
    stride = builder.entity_counts.get(person.entity.plural, person.count)
    rows = _rows_by_period(builder, variable, stride)
    if not rows:
        return None
    own = {}
    for keys, positions in _positions_by_periods(rows, person.count, stride).items():
        given = [
            when
            for when in periods
            if str(when) in keys
            and (variable.end is None or when.start.date <= variable.end)
        ]
        # Only which years the group's inputs store matters here.
        no_rows = {str(when): set() for when in given}
        for when in _stored_rows(holder, given, no_rows):
            stored = own.setdefault(when, np.zeros(person.count, dtype=bool))
            stored[positions] = True
    return _hold_earlier_rows(holder, periods, own)


def _hold_earlier_rows(holder, periods, own):
    """Add the rows whose earlier value Core keeps where a longer input that
    others gave fills their other months.

    Core's _hold_earlier_values does this where inputs carry over or are
    uprated. A row holds its own value there only if it held one in the
    earlier period.
    """
    variable = holder.variable
    if variable.set_input is not None and variable.set_input not in PERIOD_HANDLERS:
        return own
    carries = (
        holder.simulation.tax_benefit_system.auto_carry_over_input_variables
        and variable.calculate_output is None
    )
    if variable.uprating is None and not carries:
        return own
    settled = {}
    for given in periods:  # Shortest first, the order Core sets them in.
        if variable.end is not None and given.start.date > variable.end:
            continue
        spread = (
            variable.set_input is not None and given.unit != variable.definition_period
        )
        covered = _selected_input_period(variable, given) if spread else given
        inside = [
            when
            for when in {*own, *settled}
            if when == covered or (spread and covered.contains(when))
        ]
        source = None
        # Where two start together, the one that ends last carries over.
        for when in sorted(
            inside, key=lambda one: (one.start, one not in settled, one.size)
        ):
            if when in settled:
                source = when
                continue
            rows = own[when].copy()
            if source is not None:
                rows |= ~own[when] & settled[source]
            settled[when] = rows
    return {when: settled.get(when, rows) for when, rows in own.items()}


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
                # Clones and branches can copy the original input array.
                if name == SEPTEMBER_STATUS and not np.array_equal(
                    get_stored_input(holder, period, branch),
                    holder._september_inputs.get((branch, period)),
                ):
                    break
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


def observation_years(person, period):
    """Latest annual entry per person, including a directly supplied zero."""
    years = np.full(person.count, state_pension_data_year(person, period))
    if hasattr(person.simulation.dataset, "years"):
        return years
    name = "state_pension_reported"
    for when in supplied_input_periods(person, name):
        if when.start.year <= period.start.year and when == period_(when.start.year):
            value = supplied_input(person, name, when)
            rows = split_amount_rows(person, name, when, value)
            years[rows] = when.start.year
    return years


def observed_report(person, period, years):
    """Recover reports on rows filled with zero for another person's entry."""
    result = person("state_pension_reported", period)
    for year in np.unique(years):
        if year != period.start.year:
            result = np.where(
                years == year, person("state_pension_reported", int(year)), result
            )
    return result


def _by_observation(person, period, calculate, applies=None):
    """Run the scalar-year calculation once for each distinct observation."""
    years = observation_years(person, period)
    unique = np.unique(years)
    if len(unique) == 1:
        return calculate(int(unique[0]), applies)
    result = None
    for year in unique:
        rows = years == year
        values = calculate(int(year), rows if applies is None else rows & applies)
        result = values if result is None else np.where(rows, values, result)
    return result


def _report(person, period, type_year=None, *, applies=None, data_year=None) -> _Report:
    """The data-year report, read as zero on rows ``applies`` leaves out."""
    if data_year is None:
        data_year = state_pension_data_year(person, period)
    reported = person("state_pension_reported_excluding_age_addition", data_year)
    # A later declaration (including a reset to zero) revises the division
    # of the original report. Keep the age addition at observation.
    if data_year < period.start.year and not hasattr(
        person.simulation.dataset, "years"
    ):
        name = "state_pension_increase_in_payment"
        if np.any(person(name, period) >= 0):
            parameters = person.simulation.tax_benefit_system.parameters
            original, _ = declared_increase(person, period_(data_year), parameters)
            current, _ = declared_increase(person, period, parameters)
            adjustment = np.maximum(original, 0) - np.maximum(current, 0)
            reported = np.maximum(reported + adjustment, 0)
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
    return september_cpi(period) / september_cpi(data_year)


def declared_increase(person, period, parameters):
    """The increase each person declares: how much of the report for
    ``period`` it is, and what it pays in ``period``. Both are negative where
    the person has none.

    A report carried from an earlier year stays as entered, so the part of it
    that is the increase is in the prices of that year, or of the year of the
    declaration if that came later. What it pays has risen since with
    September prices, whose index starts in 2010.

    A year's input holds the negative default for those who left it out, so an
    entry for one person doesn't end what another entered for an earlier year.
    A stored value (including a projected column) is already in the prices of
    its year.
    """
    name, report_name = "state_pension_increase_in_payment", "state_pension_reported"
    latest = person(name, period)
    if np.all(latest < 0):
        return latest, latest
    entered = np.full(len(latest), -1.0)
    entry_year = np.full(len(latest), period.start.year)
    year = period
    while True:
        first = year.start.year <= FIRST_SEPTEMBER_CPI_YEAR
        if first or stored_as_input(person, name, year):
            entry = person(name, year)
            new = (entered < 0) & (entry >= 0)
            if new.any():
                report = person(report_name, year)
                if not hasattr(person.simulation.dataset, "years"):
                    report = observed_report(
                        person, year, observation_years(person, year)
                    )
                report = np.maximum(report, 0)
                entered = np.where(new, np.minimum(entry, report), entered)
                entry_year = np.where(new, year.start.year, entry_year)
        if first or np.all(entered >= 0):
            break
        year = year.last_year

    if not hasattr(person.simulation.dataset, "years"):
        years = observation_years(person, period)
        report = observed_report(person, period, years)
        report_year = np.maximum(entry_year, years)
    else:
        observed = period
        while observed.start.year > FIRST_SEPTEMBER_CPI_YEAR and not stored_as_input(
            person, report_name, observed
        ):
            observed = observed.last_year
        report_year = np.maximum(entry_year, observed.start.year)
        report = person(report_name, period)

    in_report, paid = entered.copy(), entered.copy()
    report = np.maximum(report, 0)
    for start, end in set(zip(entry_year.tolist(), report_year.tolist())):
        rows = (entered >= 0) & (entry_year == start) & (report_year == end)
        until_report = _uprating(parameters, period_(end), start)
        since_report = _uprating(parameters, period, end)
        in_report[rows] = np.minimum(entered * until_report, report)[rows]
        paid[rows] = in_report[rows] * since_report
    return in_report.astype(np.float32), paid.astype(np.float32)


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
    share = _cap_share(
        weekly, getattr(current_law_state_pension(), leaf).amount(data_year)
    )
    rate = getattr(parameters.gov.dwp.state_pension, leaf).amount(period)
    return np.where(has_type, share * rate, 0) * WEEKS_IN_YEAR


def state_pension_cap_components(person, period, parameters):
    """basic, new and additional State Pension under the cap split."""

    def calculate(year, rows):
        report = _report(person, period, applies=rows, data_year=year)
        return np.asarray(
            [
                _cap_component(person, period, parameters, report, component)
                for component in range(len(COMPONENTS))
            ],
            dtype=np.float32,
        )

    return tuple(_by_observation(person, period, calculate))


def data_year_cap_split(person, period, year=None) -> Tuple[np.ndarray, np.ndarray]:
    """The cap split of the data-year report for the data-year type.

    The share of the legislated full rate that the weekly report covers,
    capped at one, and the weekly amount above that rate: the defaults of
    the split inputs.
    """
    if year is None:
        year = state_pension_data_year(person, period)
    data_year, _, weekly, pension_type = _report(
        person, period, type_year=year, data_year=year
    )
    rates = current_law_state_pension()
    share = np.zeros(len(weekly))
    for kind, leaf in RATE_LEAVES:
        has_type = pension_type == pension_type.possible_values[kind]
        if has_type.any():
            rate = getattr(rates, leaf).amount(data_year)
            share = np.where(has_type, _cap_share(weekly, rate), share)
    cap = rate_by_type(pension_type, rates, data_year)
    return share, np.maximum(weekly - cap, 0)


def state_pension_split_input(person, period, name):
    """Preserve direct reads of projected inputs without copying their stores."""

    def calculate(year, rows):
        if period.start.year > year:
            supplied = supplied_split_input(person, name, period_(year))
            if supplied is not None:
                return supplied
        share, addon = data_year_cap_split(person, period, year)
        return share if name == FLAT_SHARE else addon

    return _by_observation(person, period, calculate)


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
    rate = getattr(parameters.gov.dwp.state_pension, leaf).amount(period)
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


def _split_in_use(person, period, data_year, *, applies=None):
    """Use only a split fitted to this person's live type and net report.

    ``applies`` marks the people whose State Pension comes from the report;
    None means everyone. An assessed award replaces the report and its split
    for the others, so their values are neither checked nor used.
    """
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

    report = _report(person, period, applies=applies, data_year=data_year)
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

    def calculate(year, rows):
        split, _ = _split_in_use(person, period, year, applies=rows)
        if split is None:
            return np.zeros(person.count, dtype=bool)
        return split[2]

    return _by_observation(person, period, calculate, applies)


def state_pension_component(person, period, parameters, component, *, applies=None):
    """basic (BASIC), new (NEW) or additional (ADDITIONAL) State Pension.

    The cap split gives it, except where a supplied split applies
    (``_split_in_use``). Outside the data year each component is worked out
    on its own, reading only what it needs; for the data year itself all
    three are fitted together (``_data_year_components``). People outside
    ``applies`` get zero.
    """

    def calculate(year, rows):
        return _component_for_year(person, period, parameters, component, year, rows)

    return _by_observation(person, period, calculate, applies)


def _component_for_year(person, period, parameters, component, year, applies):
    split, report = _split_in_use(person, period, year, applies=applies)
    if report is None:
        report = _report(person, period, applies=applies, data_year=year)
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
