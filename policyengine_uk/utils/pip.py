"""Shared logic for the PIP component categories."""

import numpy as np
from policyengine_core.periods import Period

from policyengine_uk.model_api import select
from policyengine_uk.utils.supplied_inputs import (
    rows_supplied,
    supplied_input,
    supplied_input_periods,
)
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory

# The default of the points inputs: the person was not assessed. Zero is an
# assessment that scored no points.
NOT_ASSESSED = -1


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
    covers the households it was given to: anyone in them who was not given
    one has NONE that year, and other households keep their own evidence.
    """
    category_variable = f"pip_{component}_category"
    points_variable = f"pip_{component}_points"

    # Each person's latest earlier category, and when it starts.
    carried = np.full(person.count, PIPCategory.NONE.index)
    carried_from = np.full(person.count, -np.inf)
    for category_period in supplied_input_periods(person, category_variable):
        if category_period.start >= period.start:
            break
        given = rows_supplied(person, category_variable, category_period)
        category = np.asarray(
            supplied_input(person, category_variable, category_period)
        )
        carried = np.where(given, category, carried)
        carried_from = np.where(given, _start(category_period), carried_from)

    points = np.full(person.count, NOT_ASSESSED)
    assessed_from = np.full(person.count, -np.inf)
    for points_period in supplied_input_periods(person, points_variable):
        if points_period.start > period.start:
            break
        values = supplied_input(person, points_variable, points_period)
        assessed = values != NOT_ASSESSED
        points = np.where(assessed, values, points)
        assessed_from = np.where(assessed, _start(points_period), assessed_from)

    from_points = select(
        [points >= thresholds.enhanced, points >= thresholds.standard],
        [PIPCategory.ENHANCED.index, PIPCategory.STANDARD.index],
        default=PIPCategory.NONE.index,
    )
    category = np.where(assessed_from > carried_from, from_points, carried)

    # ADP reads the legacy input, without using the PIP points thresholds.
    if include_current_category:
        current = supplied_input(person, category_variable, period)
        if current is not None:
            given = rows_supplied(person, category_variable, period)
            category = np.where(given, np.asarray(current), category)
    return category


def _start(period: Period) -> int:
    year, month, day = period.start
    return year * 10_000 + month * 100 + day
