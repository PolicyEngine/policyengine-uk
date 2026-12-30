"""Apply UC rules before combining the two parts of the tax year."""

import numpy as np

from policyengine_uk.utils.dates import birth_day
from policyengine_uk.utils.shared_calculations import shared_calculation

APRIL_TO_AUGUST = 5
PERIODS = "uc_pre_september_periods"


def pre_september_periods(person, period):
    """Count periods by birthday, independent of the part being assessed."""
    dob = birth_day(person, period)
    september = dob // 10000 + 16 + (dob % 10000 >= 901)
    year = period.start.year
    # A supplied start-of-year flag can put a 17-year-old in the last
    # five periods even where age alone would put the date last year.
    before = person("is_before_first_september_following_16th_birthday", period)
    return np.select(
        [
            september > year,
            (september == year) | (before & (person("age", period) < 18)),
        ],
        [12, APRIL_TO_AUGUST],
        default=0,
    )


def september_parts(population, period, variable):
    """Reassess ranks, limits and award floors on each side of September.

    Use the same two branches for all amounts. Each sees only full-year
    statuses, so nested calculations use the ordinary formulas. Keep the
    original precision where neither the family nor its award changes.
    """
    simulation = population.simulation
    months = simulation.populations["person"](PERIODS, period)
    crossing = months == APRIL_TO_AUGUST
    if not crossing.any():
        return None

    def amount(count):
        inputs = {PERIODS: np.where(crossing, count, months)}
        with shared_calculation(simulation, period, inputs) as branch:
            return branch.populations[population.entity.key](variable, period).copy()

    return amount(12), amount(0)


def period_total(benunit, period, amounts):
    """Annualise monthly amounts in the part being assessed.

    Where student income or a rate varies by month, a September branch
    must use just its own months. Leave other families' arithmetic alone.
    """
    person = benunit.members
    months = person(PERIODS, period)
    natural = pre_september_periods(person, period)
    changed = natural == APRIL_TO_AUGUST
    early = benunit.any(changed & (months == 12))
    late = benunit.any(changed & (months == 0))
    return np.where(
        early,
        amounts[:APRIL_TO_AUGUST].mean(axis=0) * 12,
        np.where(
            late, amounts[APRIL_TO_AUGUST:].mean(axis=0) * 12, amounts.sum(axis=0)
        ),
    )


def september_amount(population, period, variable):
    parts = september_parts(population, period, variable)
    if parts is None:
        return None
    early, late = parts
    return np.where(
        early == late,
        early,
        (
            early.astype(float) * APRIL_TO_AUGUST
            + late.astype(float) * (12 - APRIL_TO_AUGUST)
        )
        / 12,
    )
