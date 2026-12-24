"""Shared logic for the PIP component points and categories."""

import numpy as np
from policyengine_core.periods import Period

from policyengine_uk.model_api import select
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


def latest_descriptors(person, period: Period, component: str):
    """Each person's descriptors for ``component`` ("dl" or "m") in ``period``.

    Returns two dictionaries. The first gives, for each activity, the index of
    each person's latest descriptor for ``period`` or an earlier year. One
    activity's descriptor carries forward when another activity gets a new
    one, as inputs do. The second gives, for the start of each year with
    descriptors, who has one for that year. An activity with no descriptor
    input up to ``period`` is left out of the first; with none at all, both
    are empty.
    """
    descriptors = {}
    given_by_start = {}
    for activity in ACTIVITIES[component]:
        variable = f"pip_{component}_{activity}"
        descriptor_periods = [
            p
            for p in supplied_input_periods(person, variable)
            if p.start <= period.start
        ]
        if not descriptor_periods:
            continue
        latest = np.full(person.count, NOT_GIVEN)
        for descriptor_period in descriptor_periods:
            start = descriptor_period.start
            values = np.asarray(supplied_input(person, variable, descriptor_period))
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
    """Points worked out from the activity descriptors, or ``NOT_ASSESSED``.

    A person whose award uses the Adult Disability Payment schedule is scored
    on it: SSI 2022/54 schedule 1 has the same activities and descriptors.
    """
    descriptors, given_by_start = latest_descriptors(person, period, component)
    if not given_by_start:
        return np.full(person.count, NOT_ASSESSED)
    given = np.any(list(given_by_start.values()), axis=0)
    gov = parameters(period).gov
    name = {"dl": "daily_living", "m": "mobility"}[component]
    points = descriptor_points(
        person, descriptors, component, gov.dwp.pip[name].descriptor_points
    )
    uses_adp = person("uses_adp", period)
    if uses_adp.any():
        adp = gov.social_security_scotland.adult_disability_payment[name]
        adp_points = descriptor_points(
            person, descriptors, component, adp.descriptor_points
        )
        points = np.where(uses_adp, adp_points, points)
    return np.where(given, points, NOT_ASSESSED)


def category_from_points(points, thresholds):
    """The index of the category that ``points`` reach."""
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

    This leaves out the activity descriptors: ``with_descriptors`` puts in
    the category of each person who has any.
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

    from_points = category_from_points(points, thresholds)
    if category_period is None:
        return from_points
    carried = np.asarray(supplied_input(person, category_variable, category_period))
    return np.where(points_are_newer, from_points, carried)


def may_have_activity_points(person, period: Period, component: str) -> bool:
    """Whether anyone can have activity points for ``component``.

    Someone can if a descriptor was given for any year, a caller set
    ``pip_{component}_activity_points`` for ``period``, or a reform defines
    that variable differently. If not, there is nothing to work out, and the
    category is the one the model gives without descriptors.
    """
    simulation = person.simulation
    descriptors = {f"pip_{component}_{activity}" for activity in ACTIVITIES[component]}
    if any(
        name in descriptors
        for name, _, _ in getattr(simulation, "_user_input_keys", None) or ()
    ):
        return True
    # Imported when called, since these modules import this one.
    from policyengine_uk.variables.gov.dwp.pip.pip_dl_activity_points import (
        pip_dl_activity_points,
    )
    from policyengine_uk.variables.gov.dwp.pip.pip_m_activity_points import (
        pip_m_activity_points,
    )

    variable = {"dl": pip_dl_activity_points, "m": pip_m_activity_points}[component]
    return reads_nonderived_value(
        person.get_holder(variable.__name__), period, simulation.branch_name
    ) or redefines(person, variable, period)


def with_descriptors(
    person,
    period: Period,
    thresholds,
    component: str,
    category,
    *,
    adp_category=None,
):
    """``category``, but worked out again for each person with descriptors.

    A category input is stored for the whole population, with NONE for anyone
    not given one, so NONE does not show that the person has no award. For a
    person who has a descriptor of ``component`` for ``period`` or an earlier
    year, NONE therefore counts as not given, in every year. That person's category
    comes from their own latest evidence. Within a year, a category other
    than NONE comes first, then total points, then descriptors, which score
    ``pip_{component}_activity_points``. Total points of zero say that the
    person has no award.

    ``adp_category`` names the Adult Disability Payment category input, which
    comes before the PIP category for the same year. Everyone without
    descriptors keeps ``category``. Returns the index of each category.
    """
    category = np.asarray(category)
    if not may_have_activity_points(person, period, component):
        return category
    activity_total = person(f"pip_{component}_activity_points", period)
    described = activity_total != NOT_ASSESSED
    if not described.any():
        return category

    def given_up_to_period(variable):
        return {
            p.start: np.asarray(supplied_input(person, variable, p))
            for p in supplied_input_periods(person, variable)
            if p.start <= period.start
        }

    _, given_by_start = latest_descriptors(person, period, component)
    # Points with no descriptor behind them, which a caller or a reform sets,
    # are for the period itself.
    undated = described.copy()
    for given in given_by_start.values():
        undated &= ~given
    given_by_start[period.start] = given_by_start.get(period.start, False) | undated

    totals = given_up_to_period(f"pip_{component}_points")
    categories = [given_up_to_period(f"pip_{component}_category")]
    if adp_category is not None:
        categories.append(given_up_to_period(adp_category))

    none = PIPCategory.NONE.index
    from_descriptors = category_from_points(activity_total, thresholds)
    own = np.full(person.count, none)
    for start in sorted({*given_by_start, *totals}.union(*categories)):
        if start in given_by_start:
            own = np.where(given_by_start[start], from_descriptors, own)
        if start in totals:
            total = totals[start]
            own = np.where(
                total != NOT_ASSESSED, category_from_points(total, thresholds), own
            )
        for by_start in categories:
            if start in by_start:
                own = np.where(by_start[start] != none, by_start[start], own)
    return np.where(described, own, category)


def award_category(person, period: Period, component: str):
    """The index of the PIP category that each person's award is paid at.

    This is ``pip_{component}_category``, except where that was given as an
    input for ``period`` and a person with descriptors has NONE there. The
    engine doesn't run a formula for a year that has an input, so run it here
    for them.
    """
    name = f"pip_{component}_category"
    category = np.asarray(person(name, period))
    if (
        not may_have_activity_points(person, period, component)
        or supplied_input(person, name, period) is None
    ):
        return category
    described = person(f"pip_{component}_activity_points", period) != NOT_ASSESSED
    left_out = described & (category == PIPCategory.NONE.index)
    simulation = person.simulation
    variable = simulation.tax_benefit_system.get_variable(name)
    if variable.is_neutralized or not left_out.any():
        return category
    own = simulation._run_formula(variable, person, period)
    if own is None:
        return category
    own = simulation._cast_formula_result(own, variable)
    return np.where(left_out, np.asarray(own), category)
