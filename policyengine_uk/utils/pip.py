"""Shared logic for the PIP component points and categories."""

import numpy as np
from policyengine_core.periods import Period

from policyengine_uk.model_api import select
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


def standard_mobility_points_for_duty(person, period, pip, adp, uses_adp):
    """Return hidden earlier assessments and those qualifying for half duty.

    A category for someone else can hide even a pre-commencement assessment.
    Restoring that row must not establish a vehicle reduction in its own right.
    """
    points = entries(person, "pip_m_points", period, NOT_ASSESSED)
    hidden = np.zeros(person.count, dtype=bool)
    if not points:
        return hidden, hidden
    # An entered NONE ends the award. An omitted category leaves points alone.
    categories = {}
    no_award = {}
    for name in ("pip_m_category", "adp_mobility_category"):
        for year in supplied_input_periods(person, name):
            if year.start > period.start:
                break
            values = supplied_input(person, name, year)
            rows = split_amount_rows(person, name, year, values)
            categories[year.start] = categories.get(year.start, False) | rows
            if values is not None:
                ended = rows & (np.asarray(values) == PIPCategory.NONE.index)
                if ended.any():
                    no_award[year.start] = no_award.get(year.start, False) | ended
    # Only a PIP category from before the charge year hides older points.
    earlier = [
        year.start
        for year in supplied_input_periods(person, "pip_m_category")
        if year.start < period.start
    ]
    if not earlier:
        return hidden, hidden
    last_category = max(earlier)
    latest = np.full(person.count, NOT_ASSESSED)
    for start in sorted(points.keys() | categories.keys()):
        if start in points:
            values = points[start]
            given = values != NOT_ASSESSED
            assessed = _valid_assessment(person, period, start, given)
            latest = np.where(assessed, values, latest)
            # Current points already count in the unanswered-car calculation.
            hidden = np.where(
                given, start < period.start and start <= last_category, hidden
            )
        if start in categories:
            hidden &= ~categories[start]
            latest = np.where(categories[start], NOT_ASSESSED, latest)
    if not hidden.any():
        return hidden, hidden
    standard = PIPCategory.STANDARD.index

    def eligible(schedule, adp_category):
        benefit, component = (
            ("adult_disability_payment", "adp_mobility")
            if adp_category
            else ("pip", "pip_m")
        )
        if _switched_off(person, benefit, period) or _switched_off(
            person, component, period
        ):
            return False
        thresholds = schedule.mobility.points_thresholds
        level = category_from_points(latest, thresholds)
        if not (level == standard).any():
            return False
        limited = _mobility_limit(
            person,
            period,
            thresholds,
            level,
            adp_category,
            schedule.daily_living.points_thresholds,
            no_award=no_award,
        )
        return (level == standard) & (limited == standard)

    return hidden, hidden & np.where(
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


def category_from_points(points, thresholds):
    """The index of the category that ``points`` reach."""
    return select(
        [points >= thresholds.enhanced, points >= thresholds.standard],
        [PIPCategory.ENHANCED.index, PIPCategory.STANDARD.index],
        default=PIPCategory.NONE.index,
    )


def _latest_category(person, name, period, *, include_current=True):
    """Each person's last entered category, including NONE, and its year."""
    category = np.full(person.count, PIPCategory.NONE.index)
    year = np.zeros(person.count, dtype=int)
    for when in supplied_input_periods(person, name):
        if when.start > period.start or (
            not include_current and when.start == period.start
        ):
            break
        values = supplied_input(person, name, when)
        if values is not None:
            rows = split_amount_rows(person, name, when, values)
            category = np.where(rows, np.asarray(values), category)
            year = np.where(rows, when.start.year, year)
    return category, year


def scottish_mobility_award_ended(person, period, uses_adp):
    """Whose own latest Scottish mobility category is NONE, with no newer points."""
    category, year = _latest_category(person, "adp_mobility_category", period)
    assessed = np.zeros(person.count, dtype=int)
    for start, values in entries(person, "pip_m_points", period, NOT_ASSESSED).items():
        assessed = np.where(values != NOT_ASSESSED, start.year, assessed)
    ended = (year > 0) & (category == PIPCategory.NONE.index)
    return uses_adp & ended & (year >= assessed)


def scottish_enhanced_award_replaced(person, period, uses_adp, paid, schedule):
    """Whose own Scottish mobility category would pay ENHANCED without newer points."""
    name = "adp_mobility_category"
    category, _ = _latest_category(person, name, period)
    enhanced = PIPCategory.ENHANCED.index
    replaced = uses_adp & (category == enhanced) & (paid != enhanced)
    if not replaced.any():
        return replaced
    thresholds = schedule.mobility.points_thresholds
    daily = schedule.daily_living.points_thresholds
    limited = _mobility_limit(person, period, thresholds, category, name, daily)
    return replaced & (limited == enhanced)


def adp_award_category(person, period, thresholds, component, name):
    """An entered ADP category comes before PIP evidence, except for total
    points of a later year: a new determination replaces the last one
    (SSI 2022/54 regs 47 and 48).
    """
    none = PIPCategory.NONE.index
    entered, year = _latest_category(person, name, period)
    category = entered
    pip = entries(person, f"pip_{component}_category", period, none)
    points = entries(person, f"pip_{component}_points", period, NOT_ASSESSED)
    first = np.zeros(person.count, dtype=int)
    for start, values in points.items():
        newer = (values != NOT_ASSESSED) & (year > 0) & (start.year > year)
        # Within a year, a category comes before points.
        beside = pip.get(start, none)
        level = np.where(
            beside != none, beside, category_from_points(values, thresholds)
        )
        category = np.where(newer, level, category)
        first = np.where(newer & (first == 0), start.year, first)
    # After an entered NONE, nobody can claim from pension age on (reg 22).
    ended = (entered == none) & (first > 0)
    if ended.any():
        months = _months_past_award_age(person, period)
        late = months >= 12 * (period.start.year - first)
        category = np.where(ended & late, none, category)
    if year.all():
        return category
    legacy = pip_category(
        person, period, thresholds, component, include_current_category=True
    )
    return np.where(year > 0, category, legacy)


def pip_category(
    person,
    period: Period,
    thresholds,
    component: str,
    *,
    include_current_category=False,
):
    """The PIP category for ``component`` ("dl" or "m") in ``period``.

    Each person's evidence is the more recent of their
    points and the category supplied for an earlier year, which carries
    forward as it would for an input-only variable:

    - a person's points come from the latest year up to ``period`` for
      which they were assessed (points other than ``NOT_ASSESSED``);
    - they decide the category if they are for a later year than the latest
      earlier category, or if there is no earlier category;
    - otherwise the earlier category carries forward. With neither, the
      category is NONE.

    For ADP, also consider each person's current PIP category.

    This leaves out the activity points: ``with_descriptors`` puts in the
    category of each person who has any.
    """
    category_variable = f"pip_{component}_category"
    points_variable = f"pip_{component}_points"

    carried, category_year = _latest_category(
        person, category_variable, period, include_current=include_current_category
    )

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
        points_are_newer |= assessed & (points_period.start.year > category_year)

    from_points = category_from_points(points, thresholds)
    if period.start.year < 2016 and not include_current_category:
        country = person.household("country", period)
        from_points = np.where(
            country == country.possible_values.NORTHERN_IRELAND,
            PIPCategory.NONE.index,
            from_points,
        )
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


def _award_entries(person, period, component, adp_category=None, no_award=None):
    """Per-person assessment years and explicit overrides, oldest first."""
    evidence = activity_evidence(person, period, component)
    activities = evidence[1] if evidence is not None else {}
    totals = entries(person, f"pip_{component}_points", period, NOT_ASSESSED)
    # For duty, treat an entered NONE like a zero assessment
    # so that the pension limit and its one-year linking rule both apply.
    if no_award:
        for start, rows in no_award.items():
            totals[start] = np.where(rows, 0, totals.get(start, NOT_ASSESSED))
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


def _assessments(person, period, component, thresholds, adp_category, no_award=None):
    """Score each year's own descriptors before applying later changes."""
    none = PIPCategory.NONE.index
    for start, assessed, total, entered in _award_entries(
        person, period, component, adp_category, no_award
    ):
        assessed = _valid_assessment(person, period, start, assessed)
        year = period.offset(start.year - period.start.year)
        evidence = activity_evidence(person, year, component)
        score = evidence[0] if evidence is not None else NOT_ASSESSED
        points = np.where(total != NOT_ASSESSED, total, score)
        level = category_from_points(points, thresholds)
        yield (
            start.year,
            assessed & (entered == none),
            np.where(entered != none, entered, np.where(assessed, level, none)),
        )


def _months_past_award_age(person, period):
    """Months since State Pension age or 65, whichever is later
    (Welfare Reform Act 2012 s83(2) and SSI 2022/54 reg 22(2))."""
    return person("months_since_state_pension_age", period) - 12 * np.maximum(
        65 - person("state_pension_age", period), 0
    )


def _mobility_limit(
    person, period, thresholds, category, adp_category, daily_thresholds, no_award=None
):
    """Limit later increases under SI 2013/377 regs 25-27 and SSI 2022/54 reg 25."""
    if not _from_assessment(person, period, "m", adp_category).any():
        return category
    months = _months_past_award_age(person, period)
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
    for year, assessed, level in _assessments(
        person, period, "m", thresholds, adp_category, no_award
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
            person, period, thresholds, result, adp_category, daily_thresholds
        )
    if period.start.year < 2016 and not adp_category:
        return np.where(
            ni_assessment(person, period, component) & (result != -1),
            PIPCategory.NONE.index,
            result,
        )
    return result


def mobility_for_duty(person, period, schedule, points, adp_category=None):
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
    award = _mobility_limit(person, period, thresholds, raw, adp_category, daily)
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
            start: np.where(given, category_from_points(points, thresholds), -1)
            for start, given in years.items()
        },
        {
            start: np.where(
                total != NOT_ASSESSED, category_from_points(total, thresholds), -1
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

    Run the formula for omitted rows and for NONE beside activity evidence.
    """
    name = f"pip_{component}_category"
    category = np.asarray(person(name, period))
    values = supplied_input(person, name, period)
    if values is None or _switched_off(person, name, period):
        return category
    left_out = ~split_amount_rows(person, name, period, values)
    evidence = activity_evidence(person, period, component)
    if evidence is not None:
        points, _ = evidence
        left_out |= (points != NOT_ASSESSED) & (category == PIPCategory.NONE.index)
    if not left_out.any():
        return category
    own = _formula_result(person, name, period)
    return category if own is None else np.where(left_out, own, category)
