import warnings
from collections import Counter
from typing import NamedTuple, Optional, Tuple

import numpy as np
from policyengine_core.parameters import Parameter, ParameterScale
from policyengine_core.periods import period as period_
from policyengine_core.taxscales import LinearAverageRateTaxScale

from policyengine_uk.model_api import WEEKS_IN_YEAR
from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.utils.household_subset import WHOLE_POPULATION
from policyengine_uk.utils.input_dataframe_export import recorded_input
from policyengine_uk.utils.state_pension_age import new_state_pension_start
from policyengine_uk.utils.supplied_inputs import (
    _visible_branch_names,
    reads_post_load_input,
    reads_nonderived_value,
    redefines,
    supplied_input,
)
from policyengine_uk.variables.gov.dwp.state_pension_age_addition import (
    state_pension_data_year,
)

FLAT_SHARE = "state_pension_flat_share"
ADDON_WEEKLY_BASE = "state_pension_addon_weekly_base"
STATE_PENSION_SPLIT_INPUTS = (FLAT_SHARE, ADDON_WEEKLY_BASE)
# The components state_pension_component returns, by index.
COMPONENTS = (
    "basic_state_pension",
    "new_state_pension",
    "additional_state_pension",
)
BIRTHDAY = "months_since_last_birthday"
STATE_PENSION_TYPE_INPUTS = (
    "state_pension_type",
    "is_SP_age",
    "months_since_state_pension_age",
    "state_pension_age",
    "is_male",
    "gender",
    "age",
    "date_of_birth",
    BIRTHDAY,
)
DRAW_INPUTS = ("person_id", "person_weight", "household_weight")
STATE_PENSION_FIT_INPUTS = (*STATE_PENSION_TYPE_INPUTS, "state_pension_reported")
SPLIT_CACHE_INPUTS = frozenset(
    (
        *COMPONENTS,
        *STATE_PENSION_SPLIT_INPUTS,
        *STATE_PENSION_FIT_INPUTS,
    )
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

    The split cache-reset contract covers both split inputs,
    ``state_pension_reported``, the type and age inputs and the three components.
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


def _type_rule_classes(*, include_draw_dependencies=True):
    """The State Pension type and age rules and the variables they read.

    Imported when called, as in ``_component_classes``.
    """
    from policyengine_uk.variables.gov.dwp.is_SP_age import is_SP_age
    from policyengine_uk.variables.gov.dwp.months_since_state_pension_age import (
        months_since_state_pension_age,
    )
    from policyengine_uk.variables.gov.dwp.state_pension_age import state_pension_age
    from policyengine_uk.variables.gov.dwp.state_pension_type import state_pension_type
    from policyengine_uk.variables.household.demographic.date_of_birth import (
        date_of_birth,
    )
    from policyengine_uk.variables.household.demographic.gender import gender
    from policyengine_uk.variables.household.demographic.household_weight import (
        household_weight,
    )
    from policyengine_uk.variables.household.demographic.is_male import is_male
    from policyengine_uk.variables.household.demographic.months_since_last_birthday import (
        months_since_last_birthday,
    )
    from policyengine_uk.variables.household.demographic.person_id import person_id
    from policyengine_uk.variables.household.demographic.person_weight import (
        person_weight,
    )
    from policyengine_uk.variables.input.demographic import age

    rules = (
        state_pension_type,
        is_SP_age,
        months_since_state_pension_age,
        state_pension_age,
        is_male,
        age,
        date_of_birth,
        months_since_last_birthday,
        # The male State Pension age timetable uses is_male, which reads gender.
        gender,
    )
    # In simulations built from data, the birthday draw reads person_id
    # and person_weight, which reads household_weight. Their redefinitions
    # count when the fitted birthday was drawn, including a draw pinned
    # by subsampling.
    if include_draw_dependencies:
        return (*rules, person_id, person_weight, household_weight)
    return rules


def _age_rules(node, instant):
    """Timetable structure and leaf values in force at an instant."""
    if isinstance(node, Parameter):
        return type(node), node(instant)
    if isinstance(node, ParameterScale):
        scale = node(instant)
        if hasattr(scale, "amounts"):
            value_name, values = "amount", scale.amounts
        elif isinstance(scale, LinearAverageRateTaxScale):
            value_name, values = "average_rate", scale.rates
        else:
            value_name, values = "rate", scale.rates
        # Core ignores brackets without both an active threshold and the
        # value for this scale. Count active structures without their order.
        brackets = Counter()
        for bracket in node.brackets:
            children = bracket(instant)._children
            if "threshold" in children and value_name in children:
                structure = tuple(
                    (name, type(bracket.children[name]), value)
                    for name, value in sorted(children.items())
                )
                brackets[type(bracket), structure] += 1
        return type(node), type(scale), tuple(scale.thresholds), tuple(values), brackets
    return type(node), tuple(
        (name, _age_rules(child, instant))
        for name, child in sorted(node.children.items())
    )


def _type_rule_change(person, data_year):
    """Name the first exactly detected data-year change, if there is one."""
    period = period_(data_year)
    simulation = person.simulation
    # A sample pins the parent draw, but the fitted placement still
    # depends on the parent's original weights and identifiers.
    include_draw_dependencies = built_from_data(simulation) and (
        getattr(simulation, "_state_pension_fitted_draw", None) is not None
        or not reads_nonderived_value(
            simulation.get_holder(BIRTHDAY), period, simulation.branch_name
        )
    )
    for variable_class in _type_rule_classes(
        include_draw_dependencies=include_draw_dependencies
    ):
        if redefines(person, variable_class, period):
            return (
                f"a reform in force in {data_year} redefines {variable_class.__name__}"
            )
    reformed = simulation.tax_benefit_system.parameters.gov.dwp.state_pension
    current = current_law_state_pension()
    if _age_rules(reformed.age, period.start) != _age_rules(current.age, period.start):
        return (
            f"a reform in force in {data_year} changes the State Pension age timetable"
        )

    def start_by_data_year(rules):
        # state_pension_type uses the first active year. Neither a later
        # start nor a scheme that never starts can affect the data year.
        start = new_state_pension_start(rules)
        return start if start and int(start[:4]) <= data_year else None

    if start_by_data_year(reformed) != start_by_data_year(current):
        return f"a reform in force in {data_year} changes the start of the new State Pension"
    for name in STATE_PENSION_TYPE_INPUTS:
        if reads_post_load_input(simulation, name, period):
            return (
                f"an input for {name} was set after the dataset loaded for {data_year}"
            )
    return None


def type_follows_current_law(person, data_year) -> bool:
    """Whether the data-year type and age rules pass the current-law checks.

    Detects a redefined rule or dependency, a change to the age timetable's
    structure or data-year values, a change to the new State Pension's start
    up to and including the data year,
    or a type or age input for the data year set after the dataset loaded.
    Redefinitions of person_id, person_weight and household_weight count only
    when the data-year birthday was drawn, including a draw pinned by
    subsampling. Redefinitions of gender and months_since_last_birthday count in
    every case. Initial dataset columns can pin type and age inputs and keep
    the split in use. A detected cause applies to the whole simulation, even
    when every person's type and age stay the same.
    """
    return _type_rule_change(person, data_year) is None


class _Report(NamedTuple):
    data_year: int
    reported: np.ndarray  # the data-year report excluding the age addition
    weekly: np.ndarray  # the same, per week
    pension_type: np.ndarray  # in the period


def _report(person, period, type_year=None) -> _Report:
    data_year = state_pension_data_year(person, period)
    reported = person("state_pension_reported_excluding_age_addition", data_year)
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
            rate = getattr(rates, leaf).amount(data_year)
            share = np.where(has_type, _cap_share(weekly, rate), share)
    cap = rate_by_type(pension_type, rates, data_year)
    return share, np.maximum(weekly - cap, 0)


def state_pension_split_input(person, period, name):
    """Read a data-year split input directly in a projected year.

    Keep the value a caller used to get from a projected column, without
    storing the observation against another year's report.
    """
    data_year = state_pension_data_year(person, period)
    year = period.start.year
    if year > data_year and year in person.simulation.dataset.years:
        supplied = supplied_input(person, name, period_(data_year))
        if supplied is not None:
            return supplied
    share, addon = data_year_cap_split(person, period)
    return share if name == FLAT_SHARE else addon


def _rounding_tolerance(amount):
    """Allow for float32 storage of the report, share and weekly amount."""
    return 2 * np.maximum(FLOAT32.eps * amount, FLOAT32.smallest_subnormal)


def _check_split_inputs(data_year, reported, cap, share, addon, *, raw_reported=None):
    """Reject the first infeasible data-year split.

    The finiteness checks come first for each row, and the arithmetic ignores
    NumPy's floating-point errors, so a nonfinite input gets its own error
    whatever NumPy's error settings.
    """
    with np.errstate(all="ignore"):
        # Removing the age addition floors negative reports to zero,
        # including negative infinity. Check the observation as well.
        finite = np.isfinite(reported)
        if raw_reported is not None:
            finite &= np.isfinite(raw_reported)
        weekly = reported.astype(float) / WEEKS_IN_YEAR
        flat = share * cap
        tolerance = _rounding_tolerance(weekly)
        zero_report = weekly == 0
        checks = (
            (
                "state_pension_reported",
                ~finite,
                "must be a finite number",
            ),
            (FLAT_SHARE, ~np.isfinite(share), "must be a finite number"),
            (ADDON_WEEKLY_BASE, ~np.isfinite(addon), "must be a finite number"),
            (
                FLAT_SHARE,
                (share < 0)
                | (share > 1)
                | ((cap == 0) & (share != 0))
                | (flat > weekly + tolerance),
                "must be between zero and the share of the legislated full rate "
                "covered by the report, capped at one",
            ),
            (FLAT_SHARE, zero_report & (share != 0), "must be zero for a zero report"),
            (ADDON_WEEKLY_BASE, addon < -tolerance, "must be non-negative"),
            (
                ADDON_WEEKLY_BASE,
                zero_report & (addon != 0),
                "must be zero for a zero report",
            ),
            (
                ADDON_WEEKLY_BASE,
                np.abs(flat + addon - weekly) > tolerance,
                "must add up to the report excluding the age addition with "
                f"{FLAT_SHARE}",
            ),
        )
    invalid = np.logical_or.reduce([bad for _, bad, _ in checks])
    if invalid.any():
        row = np.flatnonzero(invalid)[0]
        variable, _, reason = next(check for check in checks if check[1][row])
        raise ValueError(
            f"{variable} at row {row} in {data_year} {reason}. "
            f"A reform or scenario input in force in {data_year} may have changed "
            "the person's State Pension type, State Pension age or age, for "
            "example a reform of is_male or an input for is_SP_age. "
            "To use the cap split, drop both split inputs. To keep the supplied "
            f"split under a reform, give it a date range that starts after {data_year}, "
            f"such as '{data_year + 2}-01-01.2100-12-31'."
        )


def _supplied_split(
    person, report
) -> Optional[Tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """The data-year split a dataset or user supplied, checked.

    Both inputs must be supplied for the data year itself; an input for any
    other year is not the data-year split, so it is ignored. None when
    neither was supplied for the data year, so the model's own defaults are
    never checked or used in place of the cap split.
    """
    data_year = report.data_year
    data_period = period_(data_year)
    supplied = {
        name: supplied_input(person, name, data_period)
        for name in STATE_PENSION_SPLIT_INPUTS
    }
    if all(value is None for value in supplied.values()):
        return None
    if any(value is None for value in supplied.values()):
        missing, given = (
            (ADDON_WEEKLY_BASE, FLAT_SHARE)
            if supplied[FLAT_SHARE] is not None
            else (FLAT_SHARE, ADDON_WEEKLY_BASE)
        )
        raise ValueError(
            f"{missing} must be supplied for {data_year} with {given}: the "
            "model uses the split only when both parts are supplied for the "
            "data year."
        )
    share, addon = (
        np.asarray(supplied[name], dtype=float) for name in STATE_PENSION_SPLIT_INPUTS
    )
    data_type = person("state_pension_type", data_year)
    cap = rate_by_type(data_type, current_law_state_pension(), data_year)
    _check_split_inputs(
        data_year,
        report.reported,
        cap,
        share,
        addon,
        raw_reported=person("state_pension_reported", data_year),
    )
    return share, addon, data_type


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
            # Only step candidates that need adjusting. Stepping away
            # from an exact zero would raise under strict underflow checks.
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
    """A supplied State Pension split was ignored or omitted on export."""


SPLIT_REFORM_GUIDANCE = (
    "A value given with no dates is in "
    "force from 2023 in a reform dict, and from 2000 through Reform.from_dict or "
    "parameter_changes. To keep the pair, give such a reform a date range that "
    "starts after the data year, such as 2026-01-01.2100-12-31 for a 2024 data "
    "year, or drop both inputs."
)


_IGNORED_REASONS = {
    "component": (
        "basic, new or additional State Pension is stored for {period}, or a "
        "reform redefines or abolishes one, so everyone gets the split at the "
        "legislated full rate in {period}. The model gives this warning once "
        "per simulation and data year, for the first such year it calculates: "
        "every other year in which a component is stored, redefined or "
        "abolished takes that split too, and a dataset column for a component "
        "turns the split off in every year that holds it."
    ),
    "reform": (
        "{cause}, so everyone gets the split at the legislated full rate. "
        "The change from a baseline that uses the supplied split includes "
        "the gap between the two splits. "
        f"{SPLIT_REFORM_GUIDANCE}"
    ),
}


def _warn_split_ignored(person, data_year, period, reason, *, cause=None) -> None:
    """Warn, once per simulation for each reason in ``_IGNORED_REASONS`` and
    data year, that a supplied split is ignored.

    The flag is set only once the warning is issued, so that under an
    ``error`` warnings filter every calculation that ignores the split
    raises.
    """
    simulation = person.simulation
    warned = getattr(simulation, "_state_pension_split_ignored_warned", frozenset())
    key = (reason, data_year)
    if key in warned:
        return
    warnings.warn(
        f"The State Pension split ({FLAT_SHARE} and {ADDON_WEEKLY_BASE}) "
        f"supplied for {data_year} is ignored: "
        + _IGNORED_REASONS[reason].format(period=period, cause=cause),
        StatePensionSplitIgnoredWarning,
        stacklevel=2,
    )
    simulation._state_pension_split_ignored_warned = warned | {key}


def _split_supplied(person, data_year) -> bool:
    """Whether either split input was supplied for the data year itself.

    Checked first, so that where neither was, the model calculates as it did
    before the split inputs existed: it reads neither the report nor the type
    rules for the split.
    """
    data_period = period_(data_year)
    return any(
        supplied_input(person, name, data_period) is not None
        for name in STATE_PENSION_SPLIT_INPUTS
    )


def warn_pension_split_year_change(exporter, data_year, year):
    """A pair fitted against one year's report cannot be relabelled."""
    warnings.warn(
        f"{exporter} drops the State Pension split inputs "
        f"({' and '.join(STATE_PENSION_SPLIT_INPUTS)}) for {data_year} "
        f"because the export starts in {year}. It will use the split "
        "at the legislated full rate.",
        StatePensionSplitIgnoredWarning,
        stacklevel=3,
    )


def dataset_birthday_draw(source):
    """The placement on the original population, before edits or reforms."""
    from policyengine_uk.data.dataset_schema import UKMultiYearDataset
    from policyengine_uk.simulation import Simulation

    parent = Simulation(dataset=UKMultiYearDataset(datasets=[source]))
    return parent.calculate(BIRTHDAY, int(source.time_period))


def warn_pension_split_changed(exporter, data_year, changed):
    warnings.warn(
        f"{exporter} drops the State Pension split inputs "
        f"({' and '.join(STATE_PENSION_SPLIT_INPUTS)}) for {data_year} "
        f"because {', '.join(changed)} changed after loading. "
        "Reloading will use the split at the legislated full rate.",
        StatePensionSplitIgnoredWarning,
        stacklevel=3,
    )


def pension_export_inputs(simulation, period, exporter):
    """Recorded columns for a split and its report, including absent stores.

    A calculation falls back on any post-load type or age write. On reload
    those inputs are dataset columns again, so compare values, including
    deletions. A reform itself is never part of the exported data.
    """
    inputs = {
        name: recorded_input(simulation, name, period)
        for name in STATE_PENSION_SPLIT_INPUTS
    }
    if not any(value is not None for value in inputs.values()):
        return inputs
    inputs.update(
        {
            name: recorded_input(simulation, name, period)
            for name in STATE_PENSION_FIT_INPUTS
        }
    )
    if getattr(simulation, "_state_pension_dataset_inputs", None) is None:
        # The Core adapter exports once before the UK dataset is built.
        return inputs
    original = simulation._state_pension_original_inputs
    fitted = getattr(simulation, "_state_pension_fitted_draw", None)
    if BIRTHDAY not in original and fitted is None:
        # Before sampling a reload draws from the original identifiers and
        # weights, unless a placement was explicitly added.
        inputs.update(
            {name: recorded_input(simulation, name, period) for name in DRAW_INPUTS}
        )
        if inputs[BIRTHDAY] is not None:
            fitted = dataset_birthday_draw(simulation.dataset[period.start.year])
    expected = original
    if fitted is not None:
        expected = {**original, BIRTHDAY: fitted}
    compared = STATE_PENSION_FIT_INPUTS
    if BIRTHDAY not in expected:
        compared += DRAW_INPUTS
    changed = [
        name
        for name in compared
        if not np.array_equal(inputs[name], expected.get(name))
    ]
    if changed:
        warn_pension_split_changed(exporter, period.start.year, changed)
        inputs.update(dict.fromkeys(STATE_PENSION_SPLIT_INPUTS))
    return inputs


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


def _split_in_use(person, period):
    """The supplied split and where it gives the components for the period,
    or None where it gives none, with the report where the split read it.

    It needs a split input supplied for the data year (``_split_supplied``),
    the model's own formulas for all three components in the period
    (``components_follow_formulas``), the current-law type and age for the
    data year (``type_follows_current_law``) and both inputs, checked
    (``_supplied_split``). A detected data-year change to the type or age
    rules gives the cap split to everyone and warns before checking the pair.
    Redefinitions of person_id, person_weight and household_weight count only
    when the data-year birthday was drawn, including a draw pinned by
    subsampling.
    Redefinitions of gender and months_since_last_birthday count in every case.
    With no detected change, the feasibility check still refuses a misfitting
    pair, and a pair that fits can apply without a warning.
    The supplied split applies to a person over State Pension age in the
    data year whose type in the period is their BASIC or NEW data-year type.

    The cache-reset contract covers the two split inputs, the report
    (``state_pension_reported``), the type and age inputs and the three
    components. After calculating, call ``simulation.reset_calculations()``
    after a holder's ``put_in_cache``, ``set_input`` or deletion of those values
    before calculating again. Public ``Simulation.delete_arrays`` schedules a
    refresh for the next outermost calculation and refuses another calculation
    within the same call. The record checks for a changed reason or row
    selection only when this helper runs with a supplied input. A raw write
    after all three components are cached can bypass it, as can a raw write
    that leaves the decision unchanged or removes the last supplied split input.
    """
    data_year = state_pension_data_year(person, period)
    if not _split_supplied(person, data_year):
        return None, None
    simulation = person.simulation
    if not components_follow_formulas(person, period):
        _record_split_decision(simulation, period, "component")
        _warn_split_ignored(person, data_year, period, "component")
        return None, None
    cause = _type_rule_change(person, data_year)
    if cause is not None:
        _record_split_decision(simulation, period, "reform")
        _warn_split_ignored(person, data_year, period, "reform", cause=cause)
        return None, None
    report = _report(person, period)
    supplied = _supplied_split(person, report)
    if supplied is None:
        _record_split_decision(simulation, period, "inputs")
        return None, report
    share, addon, data_type = supplied
    uses = (
        (data_type != data_type.possible_values.NONE)
        & (report.pension_type == data_type)
        & person("is_SP_age", report.data_year)
    )
    if not uses.any():
        _record_split_decision(simulation, period, "no eligible rows")
        return None, report
    _record_split_decision(simulation, period, (uses.size, np.packbits(uses).tobytes()))
    return (share, addon, uses), report


def state_pension_split_applies(person, period) -> np.ndarray:
    """Where a supplied split gives basic, new and additional State Pension
    for the period (``_split_in_use``)."""
    split, _ = _split_in_use(person, period)
    if split is None:
        return np.zeros(person.count, dtype=bool)
    return split[2]


def state_pension_component(person, period, parameters, component):
    """basic (BASIC), new (NEW) or additional (ADDITIONAL) State Pension.

    The cap split gives it, except where a supplied split applies
    (``_split_in_use``). Outside the data year each component is worked out
    on its own, reading only what it needs; for the data year itself all
    three are fitted together (``_data_year_components``).
    """
    split, report = _split_in_use(person, period)
    if report is None:
        report = _report(person, period)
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
