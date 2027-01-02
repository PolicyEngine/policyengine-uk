import warnings
from typing import NamedTuple, Tuple

import numpy as np
from policyengine_core.holders.helpers import get_stored_input
from policyengine_core.periods import period as period_

from policyengine_uk.utils.input_omissions import _record_omissions
from policyengine_uk.model_api import WEEKS_IN_YEAR
from policyengine_uk.utils.dates import (
    birth_instant_from_age,
    grid_months_to_yyyymmdd,
    yyyymmdd_to_grid_months,
)
from policyengine_uk.utils.household_subset import WHOLE_POPULATION
from policyengine_uk.utils.state_pension_age import (
    age_attaining_pensionable_age,
    months_since_attaining,
)
from policyengine_uk.utils.supplied_inputs import (
    _visible_branch_names,
    is_supplied_input,
    reads_nonderived_value,
    redefines,
    stored_as_input,
    supplied_input,
    supplied_input_periods,
    supplied_rows,
)
from policyengine_uk.utils.unrelated_inputs import people_not_given
from policyengine_uk.variables.gov.dwp.state_pension_age_addition import (
    state_pension_data_year,
)

SEPTEMBER_STATUS = "is_before_first_september_following_16th_birthday"
# UC needs to distinguish a school leaver from another family's omitted
# education, which the household model otherwise infers from age.
SEPTEMBER_INPUTS = (
    SEPTEMBER_STATUS,
    "months_since_last_birthday",
    "current_education",
    "is_in_non_advanced_education",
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
# The timetable starts on 19 July 1995. Annual inputs start on 1 January.
FIRST_TIMETABLE_YEAR = 1996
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


def _report_rate(rates, leaf, year):
    """Use the first published rate for observations before a series starts."""
    first = 2016 if leaf == "new_state_pension" else 2002
    if isinstance(year, int) and year < first:
        year = first
    return getattr(rates, leaf).amount(year)


def rate_by_type(pension_type, rates, year):
    """Each person's full weekly rate for their type in a year; zero for NONE.

    Reads a type's rate only when someone has that type, so a year before the
    new State Pension needs no new State Pension rate.
    """
    rate = np.zeros(len(pension_type))
    for kind, leaf in RATE_LEAVES:
        has_type = pension_type == pension_type.possible_values[kind]
        if has_type.any():
            rate = np.where(has_type, _report_rate(rates, leaf, year), rate)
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
    # An omitted UC choice defaults to True even beside an entered claim.
    family_inputs = (
        "benunit_rent",
        "share_of_household_rent",
        "is_couple",
        "relation_type",
        "is_married",
        "would_claim_uc",
    )
    for name in (
        FLAT_SHARE,
        ADDON_WEEKLY_BASE,
        "state_pension_reported",
        "age",
        *SEPTEMBER_INPUTS,
        "maintenance_loan_sponsor_income",
        "council_tax_reduction_liable_person",
        *week_inputs,
        *extra_names,
        *family_inputs,
    ):
        if name not in builder.input_buffer:
            continue
        population = (
            person.simulation.populations["benunit"]
            if name in family_inputs
            else person
        )
        omitted = _record_omissions(population, builder, name)
        if omitted:
            holder = population.get_holder(name)
            holder._split_omissions = omitted
            if name in SEPTEMBER_INPUTS:
                # A later full array replaces every row, even explicit zeros.
                holder._september_inputs = {
                    (branch, when): get_stored_input(holder, when, branch)
                    for branch, when in omitted
                }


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
                if name in SEPTEMBER_INPUTS and not np.array_equal(
                    get_stored_input(holder, period, branch),
                    holder._september_inputs.get((branch, period)),
                ):
                    break
                missing = omitted.get((branch, period))
                if missing is not None:
                    return ~missing
                break
    return np.ones(person.count, dtype=bool)


def explicitly_false_rows(person, name, period):
    """False entries this year, excluding omitted rows filled with false."""
    value = supplied_input(person, name, period)
    if value is None:
        return np.zeros(person.count, dtype=bool)
    return split_amount_rows(person, name, period, value) & ~value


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


def components_follow_formulas(person, period) -> np.ndarray:
    """The people for whom Core works out basic, new and additional State
    Pension for the period from the model's own formulas.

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
    nobody = np.zeros(person.count, dtype=bool)
    follow = ~nobody
    for variable_class in _component_classes():
        name = variable_class.__name__
        if _abolished(simulation, name, period):
            return nobody
        if redefines(person, variable_class, period):
            return nobody
        holder = simulation.get_holder(name)
        if reads_nonderived_value(holder, period, simulation.branch_name):
            # A situation can give a component to some households only. Core
            # works it out for the others.
            others = people_not_given(simulation, name, period)
            if others is None:
                return nobody
            follow = follow & others
    return follow


class _Report(NamedTuple):
    data_year: int
    reported: np.ndarray  # the data-year report excluding the age addition
    weekly: np.ndarray  # the same, per week
    pension_type: np.ndarray  # in the period


def observation_years(person, period):
    """Latest annual entry per person, including a directly supplied zero."""
    dataset_year = state_pension_data_year(person)
    if dataset_year is not None:
        return np.full(person.count, dataset_year)
    years = np.full(person.count, period.start.year)
    name = "state_pension_reported"
    # Split decisions cover the whole population. A formula replayed for
    # one household must still use every other person's own report year.
    for when in supplied_input_periods(person, name, all_households=True):
        if when.start.year <= period.start.year and when == period_(when.start.year):
            rows = supplied_rows(person, name, when)
            rows = rows & split_amount_rows(person, name, when, rows)
            years[rows] = when.start.year
    return years


def _birth_date_given(person, when):
    """The people with a date of birth entered for ``when``, row by row."""
    rows = supplied_rows(person, "date_of_birth", when)
    return rows & (person("date_of_birth", when) > 0) if rows.any() else rows


def _exact_age_given(person, when):
    """The people whose age for ``when`` is entered more exactly than in whole
    years: as a fraction, or with the months since their birthday."""
    age, months = person("age", when), "months_since_last_birthday"
    exact = supplied_rows(person, "age", when) & (age != np.floor(age))
    exact &= split_amount_rows(person, "age", when, exact)
    rows = supplied_rows(person, months, when)
    return exact | (rows & split_amount_rows(person, months, when, rows))


def _births(person, when):
    """Each person's instant and day of birth, from their own entries for
    ``when`` alone. Nobody else's date or age is validated."""
    instants = birth_instant_from_age(
        when.start.year, person("age", when), person("months_since_last_birthday", when)
    )
    given = _birth_date_given(person, when)
    if given.any():
        dates = np.where(given, person("date_of_birth", when), 19700106)
        instants = np.where(given, yyyymmdd_to_grid_months(dates), instants)
    return instants, grid_months_to_yyyymmdd(instants)


def _months_since_pension_age(person, period, timetable, instants, dates, rows):
    """State Pension age status in ``period`` of the people born at ``instants``."""
    male = person("is_male", period)[rows] & (dates < timetable.male.born_before)
    attained = age_attaining_pensionable_age(timetable, instants, dates, male)
    return months_since_attaining(instants, period.start.year, attained)


def pension_cohort_months(person, period, parameters):
    """Date the scheme boundary without changing age or entitlement."""
    months = person("months_since_state_pension_age", period)
    if state_pension_data_year(person) is not None:
        return months
    years = observation_years(person, period)
    earlier = years < period.start.year
    if not earlier.any():
        return months
    use = earlier & ~_birth_date_given(person, period)
    result = months.copy()
    for year in np.unique(years[use]):
        when = period_(int(year))
        rows = use & (years == year) & (person("state_pension_reported", when) > 0)
        if year < FIRST_TIMETABLE_YEAR:
            # Already drawing a pension long before the new scheme began.
            result[rows] = 12 * (period.start.year - year)
            continue
        rows &= _birth_date_given(person, when) | (
            _exact_age_given(person, when) & ~_exact_age_given(person, period)
        )
        if not rows.any():
            continue
        instants, birth = _births(person, when)
        age = period.start.year - birth // 10000 - (birth % 10000 > 1006)
        entered = supplied_rows(person, "age", period)
        entered &= split_amount_rows(person, "age", period, entered)
        rows &= ~entered | (age == np.floor(person("age", period)))
        if not rows.any():
            continue
        timetable = parameters(period).gov.dwp.state_pension.age
        result[rows] = _months_since_pension_age(
            person, period, timetable, instants[rows], birth[rows], rows
        )
    return result


def _report_age_given(person, period, when):
    """Keep an age carried into the report unless something later dates it:
    an age for the calculation year, or a birth date for the report's own."""

    def entered(at):
        rows = supplied_rows(person, "age", at)
        return rows & split_amount_rows(person, "age", at, rows)

    given = entered(when)
    if not given.all():
        undated = ~given & ~entered(period) & ~_birth_date_given(person, when)
        if undated.any():
            holder = person.get_holder("age")
            for earlier in holder.get_input_periods(person.simulation.branch_name):
                if earlier.start < when.start:
                    given |= undated & entered(earlier)
    return given


def _birth_conflicts(person, when):
    """The people whose birth date for ``when`` belongs to another age."""
    birth = person("date_of_birth", when)
    dated = when.start.year - birth // 10000 - (birth % 10000 > 1006)
    return (birth > 0) & (dated != np.floor(person("age", when)))


def _worked_out_birth_conflicts(person, when):
    """Whether somebody's birth date for ``when`` belongs to another age.

    Building a simulation from a situation works out a birth date for everybody
    once one is entered for any year. Somebody without an age for that year then
    gets the date of the default age, before an earlier age is carried into the
    year. A rebuilt simulation keeps that date, and the pension type would stop
    everybody's calculation over it. An entered date is still checked.
    """
    conflict = _birth_conflicts(person, when)
    return conflict.any() and np.any(conflict & ~_birth_date_given(person, when))


def report_age_and_basic_status(person, period, year):
    """Keep explicit report ages. Otherwise date the calculation-year cohort."""

    when = period_(year)
    age = person("age", when)
    given = _report_age_given(person, period, when)

    def basic_at_report():
        if year < FIRST_TIMETABLE_YEAR:
            return np.ones(person.count, dtype=bool)
        at = period if _worked_out_birth_conflicts(person, when) else when
        kind = person("state_pension_type", at)
        return kind == kind.possible_values.BASIC

    if np.all(given):
        return age, basic_at_report()

    # Asking for the earlier pension type can validate a supplied birth
    # date against a default age of 40. Use the current cohort instead.
    birth = person("date_of_birth", period)
    current = person("age", period)
    if is_supplied_input(person, "date_of_birth", period, birth):
        dated = period.start.year - birth // 10000 - (birth % 10000 > 1006)
        current = np.where(birth > 0, dated, current)
    inferred = current - (period.start.year - year)
    # Ask person by person. One answer for everybody would be no for a home
    # without a birth date, and send another home's date to the validator.
    born = _birth_date_given(person, when)
    if born.any():
        birth = person("date_of_birth", when)
        inferred = np.where(
            born, year - birth // 10000 - (birth % 10000 > 1006), inferred
        )
    kind = person("state_pension_type", period)
    on_basic = kind == kind.possible_values.BASIC
    if given.any() and not np.any(~given & born):
        on_basic = np.where(given, basic_at_report(), on_basic)
    return np.where(given, age, inferred), on_basic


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
        data_year = state_pension_data_year(person) or period.start.year
    # In a household the current net report includes any later declaration
    # or reset, while keeping the age addition at observation.
    # A shifted annual calculation still reads the January annual input.
    # Only the uprating and entitlement use the shifted period.
    when = (
        data_year if state_pension_data_year(person) is not None else period.start.year
    )
    reported = person("state_pension_reported_excluding_age_addition", when)
    if applies is not None:
        reported = np.where(applies, reported, np.zeros_like(reported))
    if type_year is not None and type_year < FIRST_TIMETABLE_YEAR:
        pension_type = person("state_pension_type", period).copy()
        pension_type[:] = pension_type.possible_values.BASIC.index
    elif type_year is not None and state_pension_data_year(person) is None:
        pension_type, _ = _split_cohort(
            person, period, period_(type_year), person("state_pension_type", period)
        )
    else:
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
    if period.start.year < FIRST_SEPTEMBER_CPI_YEAR:
        return 1.0
    base_year = max(data_year, FIRST_SEPTEMBER_CPI_YEAR)
    return september_cpi(period) / september_cpi(base_year)


def deferral_years(person, period):
    """The year of the claim: the report's, or that of a later weeks entry."""
    current = period.start.year
    if state_pension_data_year(person) is not None:
        return np.full(person.count, current)
    years = observation_years(person, period)
    name = "state_pension_weeks_deferred"
    holder = person.get_holder(name)
    for when in holder.get_input_periods(person.simulation.branch_name):
        if when.start.year <= current:
            missing = people_not_given(person.simulation, name, when)
            later = years < when.start.year
            rows = later if missing is None else later & ~missing
            years[rows] = when.start.year
    return years


def pension_in_year(person, period, parameters, year):
    """The annual pension before an increase in an earlier year: take the
    rises since then off each component."""
    rates = parameters.gov.dwp.state_pension
    total = person("additional_state_pension", period) / _uprating(
        parameters, period, year
    )
    for component, (_, leaf) in zip(COMPONENTS, RATE_LEAVES):
        amount = person(component, period)
        if np.any(amount):
            now = getattr(rates, leaf).amount(period)
            total = total + amount * (_report_rate(rates, leaf, year) / now)
    return total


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
                if state_pension_data_year(person) is None:
                    report = observed_report(
                        person, year, observation_years(person, year)
                    )
                report = np.maximum(report, 0)
                entered = np.where(new, np.minimum(entry, report), entered)
                entry_year = np.where(new, year.start.year, entry_year)
        if first or np.all(entered >= 0):
            break
        year = year.last_year

    if state_pension_data_year(person) is None:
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
        weekly, _report_rate(current_law_state_pension(), leaf, data_year)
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
        year = state_pension_data_year(person) or period.start.year
    if state_pension_data_year(person) is None:
        # A direct read in the report year can have a date but no age.
        # Supply its October age only to the split calculation, leaving
        # entitlement and the caller's inputs untouched.
        dated = _birth_date_given(person, period)
        if dated.any():
            missing = dated & ~_report_age_given(person, period, period)
            if missing.any():
                birth = person("date_of_birth", period)
                age = period.start.year - birth // 10000 - (birth % 10000 > 1006)
                dated_sim = person.simulation.clone(clone_tax_benefit_system=False)
                # Keep nested enum reads inside the calling formula's trace.
                dated_sim.tracer = person.simulation.tracer
                dated_sim.set_input(
                    "age", period, np.where(missing, age, person("age", period))
                )
                person = dated_sim.persons
    data_year, _, weekly, pension_type = _report(
        person, period, type_year=year, data_year=year
    )
    rates = current_law_state_pension()
    share = np.zeros(len(weekly))
    for kind, leaf in RATE_LEAVES:
        has_type = pension_type == pension_type.possible_values[kind]
        if has_type.any():
            rate = _report_rate(rates, leaf, data_year)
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


def _record_split_decision(simulation, period, decision, data_year=None) -> None:
    """Compare with the decisions inherited alongside this branch's cache."""
    ids = simulation.populations["person"].ids
    people = ids if isinstance(ids, np.ndarray) else np.fromiter(ids, dtype=object)
    by_population = getattr(simulation, "_state_pension_split_decisions", {})
    # Core's holder stores by the serialized period, including when different
    # start days can read the same stored annual entry.
    # Each observation group makes its own decision for the same payment year.
    key = (str(period), data_year)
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


def _split_cohort(person, period, when, current):
    """Use the same birth cohort as the age addition for undated reports."""
    if when == period or state_pension_data_year(person) is not None:
        return person("state_pension_type", when), person("is_SP_age", when)
    if when.start.year < FIRST_TIMETABLE_YEAR:
        kind = current.copy()
        kind[:] = current.possible_values.BASIC.index
        return kind, np.ones(person.count, dtype=bool)
    given = _report_age_given(person, period, when)
    # A precise current date also identifies the cohort at observation.
    given &= ~_birth_date_given(person, period)

    # Reaching pension age before the new scheme is a property of the
    # cohort. Move the attainment test back by the elapsed months.
    elapsed = 12 * (period.start.year - when.start.year)
    months = person("months_since_state_pension_age", period) - elapsed
    kind = current.copy()
    if given.any():
        dated = _birth_date_given(person, when)
        if np.any(_birth_conflicts(person, when) & ~(given & dated)):
            # The date of somebody without an age would stop the calculation.
            # Read only what each person entered. The report was made under
            # the actual timetable.
            timetable = current_law_state_pension()(when).age
            own = _months_since_pension_age(
                person, when, timetable, *_births(person, when), slice(None)
            )
        else:
            own = person("months_since_state_pension_age", when)
            at_report = person("state_pension_type", when)
            known = given & (at_report != at_report.possible_values.NONE)
            kind[known] = at_report[known]
        months = np.where(given, own, months)
    # A pension can begin after October, until the tax year ends. The default
    # of six months since the birthday puts a whole age exactly on 6 April.
    eligible = months >= -6
    kind[~eligible] = current.possible_values.NONE.index
    return kind, eligible


def _ambiguous_scheme(person, period, when):
    """Whole October ages straddling 6 April 1951 (men) or 1953 (women)."""
    # Pensions Act 2014 s.1(2) and Pensions Act 1995 Sch 4. The default
    # six months since the birthday puts both cohorts exactly on 6 April.
    boundary = np.where(person("is_male", period), 1951, 1953)
    possible = np.zeros(person.count, dtype=bool)
    excluded = np.zeros(person.count, dtype=bool)
    for at in {period, when}:
        age = person("age", at)
        entered = supplied_rows(person, "age", at)
        entered &= split_amount_rows(person, "age", at, entered)
        possible |= entered
        excluded |= entered & (age != at.start.year - boundary)
        months = "months_since_last_birthday"
        supplied = supplied_rows(person, months, at)
        excluded |= supplied & split_amount_rows(person, months, at, supplied)
    for at in person.get_holder("date_of_birth").get_input_periods(
        person.simulation.branch_name
    ):
        # A date before 6 April agrees with a basic pension, whichever year it
        # is entered for. Only a later one rules that pension out.
        new = person("date_of_birth", at) >= boundary * 10000 + 406
        excluded |= _birth_date_given(person, at) & new
    return possible & ~excluded


def basic_split_at_boundary(person, period, parameters):
    """Let a complete, reconciled split resolve an otherwise ambiguous age."""
    basic = np.zeros(person.count, dtype=bool)
    if state_pension_data_year(person) is not None:
        return basic
    years = observation_years(person, period)
    for year in np.unique(years[years >= 2016]):
        when = period_(int(year))
        fitted = supplied_split_input(person, SPLIT_TYPE, when)
        if fitted is None:
            continue
        rows = (years == year) & (fitted == fitted.possible_values.BASIC)
        share = supplied_split_input(person, FLAT_SHARE, when)
        addon = supplied_split_input(person, ADDON_WEEKLY_BASE, when)
        rows &= split_amount_rows(person, FLAT_SHARE, when, share)
        rows &= split_amount_rows(person, ADDON_WEEKLY_BASE, when, addon)
        if not rows.any():
            continue
        rows &= _ambiguous_scheme(person, period, when)
        if not rows.any():
            continue
        # The usual net report itself depends on the type. Remove the
        # declared increase and any basic age addition here to avoid a cycle.
        rates = current_law_state_pension()
        increase, _ = declared_increase(person, period, parameters)
        report = person("state_pension_reported", when)
        net = report - np.maximum(increase, 0)
        addition = rates.age_addition(when)
        age = year - np.where(person("is_male", period), 1951, 1953)
        weekly = (
            net.astype(float) / WEEKS_IN_YEAR - (age >= addition.age) * addition.amount
        )
        rate = rates.basic_state_pension.amount(when)
        difference = share.astype(float) * rate + addon - weekly
        basic |= (
            rows & (weekly > 0) & (np.abs(difference) <= _rounding_tolerance(weekly))
        )
    return basic


def _complete_split(person, period, data_year, applies, fitted, share, addon, has):
    """Work out the half of a split that somebody left out.

    The report is the flat share of the full rate plus the add-on, so with the
    fitted type either half gives the other. Returns both halves and the rows.
    """
    has_share, has_addon = has
    report = _report(person, period, applies=applies, data_year=data_year)
    data_type, _ = _split_cohort(
        person, period, period_(data_year), report.pension_type
    )
    kind = data_type.decode_to_str()
    rate = rate_by_type(data_type, current_law_state_pension(), data_year)
    weekly = report.reported.astype(float) / WEEKS_IN_YEAR
    rows = (has_share != has_addon) & (kind == fitted) & (rate > 0) & (weekly > 0)
    share, addon = (
        np.zeros(person.count) if value is None else value.astype(float)
        for value in (share, addon)
    )
    with np.errstate(all="ignore"):
        flat = np.where(has_share, share * rate, weekly - addon)
        rest = np.where(has_addon, addon, weekly - flat)
        tolerance = _rounding_tolerance(weekly)
        rows &= (flat >= -tolerance) & (flat <= rate + tolerance) & (rest >= -tolerance)
        flat = np.divide(flat, rate, out=np.zeros_like(weekly), where=rows)
    share = np.where(rows, np.clip(flat, 0, 1), share)
    return share, np.where(rows, np.maximum(rest, 0), addon), rows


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
    fitted = np.broadcast_to(fitted, person.count)

    def only_for(people):
        return (
            *(
                None if value is None else np.where(people, value, 0)
                for value in (share, addon)
            ),
            np.where(people, fitted, "NOT_SUPPLIED"),
        )

    if applies is not None:
        share, addon, fitted = only_for(applies)
    follow = components_follow_formulas(person, period)
    if not follow.all():
        # An empty NOT_SUPPLIED pair has no split to ignore. Incomplete
        # inputs still warn here, without validating an overridden split.
        if (
            share is None
            or addon is None
            or np.any(~follow & (fitted != "NOT_SUPPLIED"))
            or np.any(share[~follow])
            or np.any(addon[~follow])
        ):
            _warn_split_ignored(
                person,
                data_year,
                "component",
                f"a component is stored for {period}, redefined or abolished",
            )
        if not follow.any():
            _record_split_decision(simulation, period, "component", data_year)
            return None, None
        share, addon, fitted = only_for(follow)
    has_share = split_amount_rows(person, FLAT_SHARE, data_period, share) & follow
    has_addon = (
        split_amount_rows(person, ADDON_WEEKLY_BASE, data_period, addon) & follow
    )
    if applies is not None:
        has_share, has_addon = has_share & applies, has_addon & applies
    half = has_share != has_addon
    household = state_pension_data_year(person) is None
    typed = half & (fitted != "NOT_SUPPLIED")
    if household and period != data_period and typed.any():
        has = has_share, has_addon
        completed = _complete_split(
            person, period, data_year, applies, fitted, share, addon, has
        )
        if completed[2].any():
            share, addon, rows = completed
            has_share, has_addon = has_share | rows, has_addon | rows
            half = half & ~rows
    if half.any() and period != data_period:
        # Where a component entered for the year of the report took the place
        # of half a split, later years don't go back to that half either. In a
        # household they leave it out unless the type settles it. A dataset is refused,
        # because its one data year feeds every other year.
        leave_out = half & ~components_follow_formulas(person, data_period)
        if state_pension_data_year(person) is None:
            if np.any(half & ~leave_out):
                _warn_split_ignored(
                    person, data_year, "half", "only one of its two amounts is entered"
                )
            leave_out = half
        share, addon, fitted = only_for(~leave_out)
        has_share, has_addon = has_share & ~leave_out, has_addon & ~leave_out
        half = half & ~leave_out
    incomplete = np.flatnonzero(half)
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
    data_type, eligible = _split_cohort(
        person, period, data_period, report.pension_type
    )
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
        & eligible
    )
    if not uses.any():
        _record_split_decision(simulation, period, "no eligible rows", data_year)
        return None, report
    _record_split_decision(
        simulation, period, (uses.size, np.packbits(uses).tobytes()), data_year
    )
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
