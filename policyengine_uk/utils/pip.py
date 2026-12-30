"""Shared logic for the PIP component points and categories."""

import numpy as np
from policyengine_core.periods import Period

from policyengine_uk.model_api import WEEKS_IN_YEAR, select
from policyengine_uk.utils.state_pension import split_amount_rows
from policyengine_uk.utils.supplied_inputs import (
    reads_nonderived_value,
    redefines,
    supplied_input,
    supplied_input_periods,
)
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory

# The default of the points inputs: the person was not assessed. Zero is an
# assessment that scored no points.
NOT_ASSESSED = -1

# The activities in SI 2013/377 Schedule 1, Part 2 (daily living, "dl") and
# Part 3 (mobility, "m"), in the order of the Schedule. The input
# ``pip_{component}_{activity}`` holds the descriptor that applies to a person,
# and ``descriptor_points.{activity}`` holds what each descriptor scores.
ACTIVITIES = {
    "dl": (
        "preparing_food",
        "taking_nutrition",
        "managing_therapy",
        "washing_and_bathing",
        "managing_toilet_needs",
        "dressing_and_undressing",
        "communicating_verbally",
        "reading_and_understanding",
        "engaging_with_people",
        "making_budgeting_decisions",
    ),
    "m": (
        "planning_and_following_journeys",
        "moving_around",
    ),
}
# The first member of each descriptor Enum, NOT_GIVEN, and its default.
NOT_GIVEN = 0


def entries(person, variable: str, period: Period, missing) -> dict:
    """What was entered for ``variable`` for ``period`` and earlier years.

    Returns the array entered for the start of each year, earliest first. An
    entry for one person is stored for everyone, with the variable's default,
    ``missing``, for the others. So ``missing`` never counts as an entry, and
    a year in which everyone has it is left out.
    """
    by_start = {}
    for entry_period in supplied_input_periods(person, variable):
        start = entry_period.start
        if start > period.start:
            break
        values = supplied_input(person, variable, entry_period)
        if values is None:
            continue
        values = np.asarray(values)
        given = values != missing
        if given.any():
            by_start[start] = np.where(given, values, by_start.get(start, missing))
    return by_start


def _valid_assessment(person, period, start, assessed):
    # SR 2016/215 art 3: earlier NI scores cannot establish an award.
    if start.year < 2016:
        country = person.household("country", period)
        return assessed & (country != country.possible_values.NORTHERN_IRELAND)
    return assessed


def standard_mobility_points_for_duty(person, period, parameters, pip, adp, uses_adp):
    """Whose latest own mobility entry is a standard points assessment?"""
    points = entries(person, "pip_m_points", period, NOT_ASSESSED)
    if not points:
        return False
    # Only duty distinguishes an entered NONE from an omitted category.
    categories = {}
    for name in ("pip_m_category", "adp_mobility_category"):
        for year in supplied_input_periods(person, name):
            if year.start > period.start:
                break
            values = supplied_input(person, name, year)
            rows = split_amount_rows(person, name, year, values)
            categories[year.start] = categories.get(year.start, False) | rows
    latest = np.full(person.count, NOT_ASSESSED)
    for start in sorted(points.keys() | categories.keys()):
        if start in points:
            values = points[start]
            assessed = _valid_assessment(person, period, start, values != NOT_ASSESSED)
            latest = np.where(assessed, values, latest)
        if start in categories:
            latest = np.where(categories[start], NOT_ASSESSED, latest)
    standard = PIPCategory.STANDARD.index

    def eligible(schedule, adp_category):
        thresholds = schedule.mobility.points_thresholds
        level = category_from_points(person, period, latest, thresholds)
        if not (level == standard).any():
            return False
        limited = _mobility_limit(
            person,
            period,
            parameters,
            thresholds,
            level,
            adp_category,
            schedule.daily_living.points_thresholds,
        )
        return (level == standard) & (limited == standard)

    return np.where(
        uses_adp, eligible(adp, "adp_mobility_category"), eligible(pip, None)
    )


def latest_descriptors(person, period: Period, component: str):
    """Each person's descriptors for ``component`` ("dl" or "m") in ``period``.

    Returns two dictionaries. The first gives, for each activity, the index of
    each person's latest descriptor for ``period`` or an earlier year. One
    activity's descriptor carries forward when another activity gets a new
    one, as inputs do. The second gives, for the start of each year with
    descriptors, who has one for that year. An activity that nobody has a
    descriptor for up to ``period`` is left out of the first; with none at
    all, both are empty.
    """
    descriptors = {}
    given_by_start = {}
    for activity in ACTIVITIES[component]:
        entered = entries(person, f"pip_{component}_{activity}", period, NOT_GIVEN)
        if not entered:
            continue
        latest = np.full(person.count, NOT_GIVEN)
        for start, values in entered.items():
            given = values != NOT_GIVEN
            latest = np.where(given, values, latest)
            given_by_start[start] = given_by_start.get(start, False) | given
        descriptors[activity] = latest
    return descriptors, given_by_start


def descriptor_points(person, descriptors, component: str, schedule):
    """The points that ``descriptors`` (see ``latest_descriptors``) score.

    ``schedule`` is the ``descriptor_points`` parameter node of a component.
    Each activity adds the points of its one descriptor (SI 2013/377 regs 5(2)
    and 6(2)). An activity with no descriptor adds nothing.
    """
    system = person.simulation.tax_benefit_system
    total = np.zeros(person.count)
    for activity, chosen in descriptors.items():
        variable = system.get_variable(f"pip_{component}_{activity}")
        scores = [
            0 if item.index == NOT_GIVEN else schedule[activity][item.name]
            for item in variable.possible_values
        ]
        total = total + np.array(scores, dtype=float)[chosen]
    return total


def activity_points(person, period: Period, parameters, component: str):
    """Each person's points for the activities, or ``NOT_ASSESSED``.

    They come from the person's descriptors, or from the
    ``pip_{component}_activity_points`` entered for them, whichever is for
    the later year. Points entered for a year replace the descriptors of that
    year.

    A person whose award uses the Adult Disability Payment schedule is scored
    on it: SSI 2022/54 schedule 1 has the same activities and descriptors.
    """
    points = np.full(person.count, float(NOT_ASSESSED))
    descriptors, given_by_start = latest_descriptors(person, period, component)
    entered = entries(person, f"pip_{component}_activity_points", period, NOT_ASSESSED)
    if given_by_start:
        gov = parameters(period).gov
        name = {"dl": "daily_living", "m": "mobility"}[component]
        scored = descriptor_points(
            person, descriptors, component, gov.dwp.pip[name].descriptor_points
        )
        uses_adp = person("uses_adp", period)
        if uses_adp.any():
            adp = gov.social_security_scotland.adult_disability_payment[name]
            adp_scored = descriptor_points(
                person, descriptors, component, adp.descriptor_points
            )
            scored = np.where(uses_adp, adp_scored, scored)
    for start in sorted({*given_by_start, *entered}):
        if start in given_by_start:
            points = np.where(given_by_start[start], scored, points)
        if start in entered:
            points = np.where(entered[start] != NOT_ASSESSED, entered[start], points)
    return points


def category_from_points(person, period, points, thresholds):
    """Apply the claim age only to scores, before explicit awards take priority."""
    # SI 2013/387 reg 5 and SSI 2022/54 reg 22(1)(a).
    points = np.where(person("age", period) >= 16, points, NOT_ASSESSED)
    return select(
        [points >= thresholds.enhanced, points >= thresholds.standard],
        [PIPCategory.ENHANCED.index, PIPCategory.STANDARD.index],
        default=PIPCategory.NONE.index,
    )


def pip_category(
    person,
    period: Period,
    thresholds,
    component: str,
    *,
    include_current_category=False,
):
    """The PIP category for ``component`` ("dl" or "m") in ``period``.

    A category supplied for the period is an input, so this only runs when
    there is none. Each person's evidence is then the more recent of their
    points and the category supplied for an earlier year, which carries
    forward as it would for an input-only variable:

    - a person's points come from the latest year up to ``period`` for
      which they were assessed (points other than ``NOT_ASSESSED``);
    - they decide the category if they are for a later year than the latest
      earlier category, or if there is no earlier category;
    - otherwise the earlier category carries forward. With neither, the
      category is NONE.

    Points are decided per person: one person's points for a year leave
    another person's carried category alone. A category supplied for a year
    is stored for the whole population, so it applies to everyone that year,
    with NONE for anyone not given one, as before the points existed.

    This leaves out the activity points: ``with_descriptors`` puts in the
    category of each person who has any.
    """
    category_variable = f"pip_{component}_category"
    points_variable = f"pip_{component}_points"

    # ADP reads the legacy input, without using the PIP points thresholds.
    if include_current_category:
        current_category = supplied_input(person, category_variable, period)
        if current_category is not None:
            return np.asarray(current_category)

    earlier_categories = [
        p
        for p in supplied_input_periods(person, category_variable)
        if p.start < period.start
    ]
    category_period = earlier_categories[-1] if earlier_categories else None

    points = np.full(person.count, NOT_ASSESSED)
    # Whether the person's latest points are for a later year than the
    # latest earlier category (always, if there is no such category).
    points_are_newer = np.zeros(person.count, dtype=bool)
    for points_period in supplied_input_periods(person, points_variable):
        if points_period.start > period.start:
            break
        values = supplied_input(person, points_variable, points_period)
        assessed = values != NOT_ASSESSED
        points = np.where(assessed, values, points)
        points_are_newer = np.where(
            assessed,
            category_period is None or points_period.start > category_period.start,
            points_are_newer,
        )

    from_points = category_from_points(person, period, points, thresholds)
    if period.start.year < 2016 and not include_current_category:
        country = person.household("country", period)
        from_points = np.where(
            country == country.possible_values.NORTHERN_IRELAND,
            PIPCategory.NONE.index,
            from_points,
        )
    if category_period is None:
        return from_points
    carried = np.asarray(supplied_input(person, category_variable, category_period))
    return np.where(points_are_newer, from_points, carried)


def _switched_off(person, name: str, period: Period) -> bool:
    """Whether a reform neutralizes or abolishes ``name``, so that everyone
    has its default. The baseline has no ``gov.abolitions``."""
    system = person.simulation.tax_benefit_system
    if system.get_variable(name).is_neutralized:
        return True
    abolitions = system.parameters.gov.children.get("abolitions")
    return (
        abolitions is not None
        and name in abolitions.children
        and bool(system.parameters(period).gov.abolitions[name])
    )


def _formula_result(person, name: str, period: Period):
    """What the formula of ``name`` gives, or None if it has none. The engine
    doesn't run a formula for a year that has an input, so this does."""
    simulation = person.simulation
    variable = simulation.tax_benefit_system.get_variable(name)
    result = simulation._run_formula(variable, person, period)
    if result is None:
        return None
    return np.asarray(simulation._cast_formula_result(result, variable))


def activity_evidence(person, period: Period, component: str):
    """Each person's activity points for ``period``, and who has evidence of
    them from which year.

    The points are ``pip_{component}_activity_points``. Where those were
    entered for ``period`` for some people, the others are worked out here.
    The years are a dictionary from the start of each year to the people with
    a descriptor, or activity points, entered for it.

    Returns None if there is nothing to work out: nobody has a descriptor or
    activity points for ``period`` or an earlier year, and neither a reform
    nor a scenario sets the points another way.
    """
    # Imported when called, since these modules import this one.
    from policyengine_uk.variables.gov.dwp.pip.pip_dl_activity_points import (
        pip_dl_activity_points,
    )
    from policyengine_uk.variables.gov.dwp.pip.pip_m_activity_points import (
        pip_m_activity_points,
    )

    name = f"pip_{component}_activity_points"
    simulation = person.simulation
    names = {f"pip_{component}_{activity}" for activity in ACTIVITIES[component]}
    names.add(name)
    years = {}
    # Look at the names on record first: most simulations have none of these.
    if any(
        recorded in names
        for recorded, _, _ in getattr(simulation, "_user_input_keys", None) or ()
    ):
        _, years = latest_descriptors(person, period, component)
        for start, values in entries(person, name, period, NOT_ASSESSED).items():
            years[start] = years.get(start, False) | (values != NOT_ASSESSED)
    variable = {"dl": pip_dl_activity_points, "m": pip_m_activity_points}[component]
    if (
        not years
        and not reads_nonderived_value(
            person.get_holder(name), period, simulation.branch_name
        )
        and not redefines(person, variable, period)
    ):
        return None
    if _switched_off(person, name, period):
        return None

    points = np.asarray(person(name, period))
    if supplied_input(person, name, period) is not None:
        worked_out = _formula_result(person, name, period)
        if worked_out is not None:
            points = np.where(points != NOT_ASSESSED, points, worked_out)
    # Points with no entry behind them, which a reform or a scenario sets, are
    # for the period itself.
    undated = points != NOT_ASSESSED
    for given in years.values():
        undated &= ~given
    if undated.any():
        years[period.start] = years.get(period.start, False) | undated
    return points, years


def _award_entries(person, period, component, adp_category=None):
    """Per-person assessment years and explicit overrides, oldest first."""
    evidence = activity_evidence(person, period, component)
    activities = evidence[1] if evidence is not None else {}
    totals = entries(person, f"pip_{component}_points", period, NOT_ASSESSED)
    none = PIPCategory.NONE.index
    categories = entries(person, f"pip_{component}_category", period, none)
    if adp_category:
        for start, values in entries(person, adp_category, period, none).items():
            categories[start] = np.where(
                values != none, values, categories.get(start, none)
            )
    for start in sorted({*activities, *totals, *categories}):
        total = totals.get(start, NOT_ASSESSED)
        category = categories.get(start, none)
        assessed = activities.get(start, False) | (total != NOT_ASSESSED)
        yield start, assessed, total, category


def _from_assessment(person, period, component, adp_category=None):
    """A positive category wins over points entered for the same year."""
    assessed = np.zeros(person.count, dtype=bool)
    for _, given, _, category in _award_entries(
        person, period, component, adp_category
    ):
        assessed = (assessed | given) & (category == PIPCategory.NONE.index)
    return assessed


def ni_assessment(person, period, component):
    """SR 2016/215 art 3 brought Part 5 into force on 20 June 2016."""
    country = person.household("country", period)
    return (country == country.possible_values.NORTHERN_IRELAND) & _from_assessment(
        person, period, component
    )


def pip_weeks(person, period, component, full_year):
    """Count complete weeks from 20 June 2016 through 5 April 2017 in NI."""
    if period.start.year == 2016:
        return np.where(ni_assessment(person, period, component), 41, full_year)
    return full_year


def _mobility_payments(person, period, parameters, living):
    """Match supplied amounts to whole awards, to the penny, at prior rates."""
    none = PIPCategory.NONE.index
    standard = PIPCategory.STANDARD.index
    enhanced = PIPCategory.ENHANCED.index
    payments = {}
    for name in ("pip", "pip_m", "adp_mobility"):
        for year in supplied_input_periods(person, name):
            start = year.start
            if start >= period.start or start.year < 2015:
                continue
            amount = supplied_input(person, name, year)
            if amount is None:
                continue
            gov = parameters(year).gov
            schedule = gov.dwp.pip
            weeks = WEEKS_IN_YEAR
            if name == "adp_mobility":
                schedule = gov.social_security_scotland.adult_disability_payment
                if not schedule.in_effect:
                    continue
            else:
                weeks = pip_weeks(person, year, "m", weeks)
            paid = np.rint(np.asarray(amount, dtype=float) * 100)
            if name == "pip":
                # Only subtract a daily living award evidenced for this year.
                daily = next((a for y, _, a in living if y == start.year), none)
                rates = schedule.daily_living
                weekly = np.where(daily == enhanced, rates.enhanced, rates.standard)
                daily_weeks = pip_weeks(person, year, "dl", WEEKS_IN_YEAR)
                paid = np.where(
                    daily != none,
                    paid - np.rint(100 * weekly * daily_weeks),
                    0,
                )
            rates = schedule.mobility
            level = np.where(
                paid == np.rint(100 * weeks * rates.enhanced),
                enhanced,
                np.where(paid == np.rint(100 * weeks * rates.standard), standard, none),
            )
            payments[start] = np.where(level != none, level, payments.get(start, none))
    return payments


def _assessments(person, period, component, thresholds, adp_category, payments=None):
    """Score each year's own descriptors before applying later changes."""
    none = PIPCategory.NONE.index
    history = {
        start: (assessed, total, entered)
        for start, assessed, total, entered in _award_entries(
            person, period, component, adp_category
        )
    }
    payments = payments or {}
    for start in sorted(history.keys() | payments.keys()):
        assessed, total, entered = history.get(start, (False, NOT_ASSESSED, none))
        if start in payments:
            entered = np.where(entered != none, entered, payments[start])
        assessed = _valid_assessment(person, period, start, assessed)
        year = period.offset(start.year - period.start.year)
        evidence = activity_evidence(person, year, component)
        score = evidence[0] if evidence is not None else NOT_ASSESSED
        points = np.where(total != NOT_ASSESSED, total, score)
        level = category_from_points(person, period, points, thresholds)
        yield (
            start.year,
            assessed & (entered == none),
            np.where(entered != none, entered, np.where(assessed, level, none)),
        )


def _mobility_limit(
    person, period, parameters, thresholds, category, adp_category, daily_thresholds
):
    """Limit later increases under SI 2013/377 regs 25-27 and SSI 2022/54 reg 25."""
    if not _from_assessment(person, period, "m", adp_category).any():
        return category
    # Welfare Reform Act 2012 s83(2) and SSI 2022/54 reg 22(2).
    months = person("months_since_state_pension_age", period) - 12 * np.maximum(
        65 - person("state_pension_age", period), 0
    )
    if not (months >= 0).any():
        return category

    none = PIPCategory.NONE.index
    standard = PIPCategory.STANDARD.index
    enhanced = PIPCategory.ENHANCED.index
    daily = "adp_daily_living_category" if adp_category else None
    living = list(_assessments(person, period, "dl", daily_thresholds, daily))
    previous = np.full(person.count, -1)
    limit = np.full(person.count, -1)
    ended = np.full(person.count, -1)
    former = np.full(person.count, none)
    payments = _mobility_payments(person, period, parameters, living)
    for year, assessed, level in _assessments(
        person, period, "m", thresholds, adp_category, payments
    ):
        # A prior daily living award alone is evidence of no mobility.
        # Missing entries, including other people's defaults, are not.
        for earlier, _, award in living:
            if earlier < year:
                previous = np.where((previous == -1) & (award != none), none, previous)

        # Date the change, not the year a pre-pension increase carries into.
        after = months >= 12 * (period.start.year - year)
        given = assessed | (level != none)
        # Regs 27(4) and 25(4) link an award ending within one year.
        # At annual resolution use the first zero assessment as its end.
        linked = (previous == none) & (year == ended + 1)
        ceiling = np.where(linked, former, previous)
        limit = np.where(given, np.where(assessed & after, ceiling, -1), limit)
        stopping = (
            assessed
            & (level == none)
            & ((previous == standard) | (previous == enhanced))
        )
        ended = np.where(stopping, year, ended)
        former = np.where(stopping, previous, former)
        level = np.where((limit == standard) & (level == enhanced), standard, level)
        previous = np.where(given, np.where(limit == none, none, level), previous)

    capped = np.where((limit == standard) & (category == enhanced), standard, category)
    return np.where(limit == none, none, capped)


def with_descriptors(
    person,
    period,
    parameters,
    thresholds,
    component,
    category,
    *,
    adp_category=None,
    daily_thresholds=None,
):
    """Apply the dates and mobility restrictions only to assessed awards."""
    result = _with_descriptors(
        person, period, thresholds, component, category, adp_category=adp_category
    )
    if component == "m":
        result = _mobility_limit(
            person,
            period,
            parameters,
            thresholds,
            result,
            adp_category,
            daily_thresholds,
        )
    if period.start.year < 2016 and not adp_category:
        return np.where(
            ni_assessment(person, period, component) & (result != -1),
            PIPCategory.NONE.index,
            result,
        )
    return result


def mobility_for_duty(person, period, parameters, schedule, points, adp_category=None):
    """Return the person's own activity award and whether only the age cap
    made it standard. An unanswered car must not become exempt just because
    a reassessment now keeps the previous standard rate.
    """
    thresholds = schedule.mobility.points_thresholds
    missing = np.full(person.count, -1)
    daily = schedule.daily_living.points_thresholds
    if period.start.year < 2016:
        return with_descriptors(
            person,
            period,
            parameters,
            thresholds,
            "m",
            missing,
            adp_category=adp_category,
            daily_thresholds=daily,
        ), np.zeros(person.count, dtype=bool)
    own = _with_descriptors(
        person, period, thresholds, "m", missing, adp_category=adp_category
    )
    raw = np.where(own >= 0, own, points)
    award = _mobility_limit(
        person, period, parameters, thresholds, raw, adp_category, daily
    )
    capped = (raw == PIPCategory.ENHANCED.index) & (award == PIPCategory.STANDARD.index)
    # Keep the existing treatment of other people's category defaults.
    return np.where((own >= 0) | (raw != award), award, missing), capped


def _with_descriptors(
    person,
    period: Period,
    thresholds,
    component: str,
    category,
    *,
    adp_category=None,
):
    """``category``, but worked out again for each person with activity points.

    Those are the people who have a descriptor of ``component``, or
    ``pip_{component}_activity_points``, for ``period`` or an earlier year
    (``activity_evidence``). Each one's category comes from their own
    entries. The latest year with an entry decides. Within a year, a category
    other than NONE comes first, then total points, then activity points,
    then descriptors.

    An entry for one person is stored for the whole population, with the
    default for everyone else, so a default is never evidence: not -1 points,
    and not a category of NONE, in any year. Total points of zero say that
    the person has no award.

    ``adp_category`` names the Adult Disability Payment category input, which
    comes before the PIP category for the same year. Everyone else keeps
    ``category``. Returns the index of each category.
    """
    category = np.asarray(category)
    evidence = activity_evidence(person, period, component)
    if evidence is None:
        return category
    points, years = evidence

    none = PIPCategory.NONE.index
    # In the order they are applied within a year, the last one winning.
    kinds = [
        {
            start: np.where(
                given, category_from_points(person, period, points, thresholds), -1
            )
            for start, given in years.items()
        },
        {
            start: np.where(
                total != NOT_ASSESSED,
                category_from_points(person, period, total, thresholds),
                -1,
            )
            for start, total in entries(
                person, f"pip_{component}_points", period, NOT_ASSESSED
            ).items()
        },
    ]
    for variable in (f"pip_{component}_category", adp_category):
        if variable is not None:
            kinds.append(
                {
                    start: np.where(entered != none, entered, -1)
                    for start, entered in entries(
                        person, variable, period, none
                    ).items()
                }
            )

    own = np.full(person.count, none)
    for start in sorted(set().union(*kinds)):
        for by_start in kinds:
            if start in by_start:
                own = np.where(by_start[start] >= 0, by_start[start], own)
    return np.where(points != NOT_ASSESSED, own, category)


def award_category(person, period: Period, component: str):
    """The index of the PIP category that each person's award is paid at.

    This is ``pip_{component}_category``, except where that was given as an
    input for ``period`` and a person with activity points has NONE there:
    then it is what the variable's formula gives them.
    """
    name = f"pip_{component}_category"
    category = np.asarray(person(name, period))
    if supplied_input(person, name, period) is None or _switched_off(
        person, name, period
    ):
        return category
    evidence = activity_evidence(person, period, component)
    if evidence is None:
        return category
    points, _ = evidence
    left_out = (points != NOT_ASSESSED) & (category == PIPCategory.NONE.index)
    if not left_out.any():
        return category
    own = _formula_result(person, name, period)
    return category if own is None else np.where(left_out, own, category)
