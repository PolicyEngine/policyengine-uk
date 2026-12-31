"""Apply UC rules before combining the two parts of the tax year."""

from functools import wraps

import numpy as np

from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.utils.dates import birth_day
from policyengine_uk.utils.household_subset import (
    SHARED_CALCULATIONS,
    WHOLE_POPULATION,
    household_subset,
)
from policyengine_uk.utils.shared_calculations import _keep, shared_calculation
from policyengine_uk.utils.supplied_inputs import is_supplied_input

APRIL_TO_AUGUST = 5
PERIODS = "uc_pre_september_periods"

# These annual amounts do not depend on the September replacement. In
# particular, share the taxes used to assess Pension Credit, not the award.
ANNUAL_RESULTS = (
    "child_benefit",
    "state_pension",
    "income_tax",
    "national_insurance",
    "wtc_terminated_by_universal_credit_claim",
    "uc_earned_income_before_work_allowance",
    "pension_credit_income_tax_without_earnings",
    "legacy_means_test_uncounted_income_tax_without_earnings",
)


def pre_september_periods(person, period):
    """Count periods by birthday, independent of the part being assessed."""
    before = person("is_before_first_september_following_16th_birthday", period)
    if built_from_data(person.simulation):
        return 12 * before
    dob = birth_day(person, period)
    september = dob // 10000 + 16 + (dob % 10000 >= 901)
    year = period.start.year
    # A supplied start-of-year flag can put a 17-year-old in the last
    # five periods even where age alone would put the date last year.
    return np.select(
        [
            # An entered flag outside the possible crossing ages still
            # establishes the annual route. There is no birthday to split.
            (september > year) | (before & (person("age", period) >= 18)),
            (september == year) | before,
        ],
        [12, APRIL_TO_AUGUST],
        default=0,
    )


def calendar_periods(person, period):
    """Reuse the calculated calendar unless a branch replaced it."""
    months = person(PERIODS, period)
    if is_supplied_input(person, PERIODS, period, months):
        return pre_september_periods(person, period)
    return months


def september_leavers(person, period, mask):
    """Young people without the education or training route after August."""
    studying = (
        person(
            "meets_qualifying_young_person_education_or_training_condition_for_universal_credit",
            period,
        )
        & person(
            "meets_qualifying_young_person_entry_condition_for_universal_credit", period
        )
        & person(
            "meets_qualifying_young_person_terminal_date_condition_for_universal_credit",
            period,
        )
    )
    return mask & ~studying


def needs_split(person, period, mask):
    """Keep all crossings in a home if education ends or care costs can change."""
    households = person.simulation.populations["household"]
    affected = households.any(
        september_leavers(person, period, mask)
        | (person("childcare_expenses", period) > 0)
    )
    return mask & households.project(affected)


def september_parts(population, period, variable, ordinary=None):
    """Reassess ranks, limits and award floors on each side of September.

    Use the same two branches for all amounts. Each sees only full-year
    statuses, so nested calculations use the ordinary formulas. Keep the
    original precision where neither the family nor its award changes.
    """
    simulation = population.simulation
    person = simulation.populations["person"]
    months = person(PERIODS, period)
    crossing = months == APRIL_TO_AUGUST
    if not crossing.any():
        return None
    crossing = needs_split(person, period, crossing)
    if not crossing.any():
        return None

    entity = population.entity.key
    trace = simulation.tracer if simulation.trace else None
    keys = [(period, trace, PERIODS, count) for count in (12, 0)]

    def read(group):
        branch = group.simulation
        if branch is not simulation and reuse:
            # A branch that holds every home needs no positions. The ones it
            # copied belong to the selection this simulation may itself be.
            count = branch.populations["person"].count
            positions = (
                None if count == person.count else getattr(branch, WHOLE_POPULATION)[1]
            )
            for name in ANNUAL_RESULTS:
                values = simulation.get_array(name, period)
                if values is not None and branch.get_array(name, period) is None:
                    holder = branch.get_holder(name)
                    if positions is not None:
                        values = values[positions[holder.variable.entity.key]]
                    holder.put_in_cache(
                        values.copy(),
                        period,
                        branch.branch_name,
                        derived=True,
                    )
        return variable(group) if callable(variable) else group(variable, period)

    # Run the ordinary dependencies first. They may themselves create the
    # two branches, so look up the saved calculations only afterwards.
    # Read only this simulation's results, including its own reform and
    # input replacements. A branch's existing inputs always take precedence.
    reuse = not simulation.trace

    def annual():
        return ordinary() if ordinary is not None else read(population)

    base = annual() if reuse else None
    kept = getattr(simulation, SHARED_CALCULATIONS, {})

    def combine(positions, parts):
        whole = base if reuse else annual()
        results = []
        for part in parts:
            result = np.array(whole, dtype=np.result_type(whole, part), copy=True)
            result[..., positions] = part
            results.append(result)
        return tuple(results)

    if all(key in kept for key in keys):
        early, late = (kept[key] for key in keys)
        positions = getattr(early, WHOLE_POPULATION)[1][entity]
        parts = [read(branch.populations[entity]) for branch in (early, late)]
        return combine(positions, parts)

    # Start with inputs only: neither part should inherit computed annual
    # awards. The shared calculation owns cache creation and invalidation.
    with (
        shared_calculation(simulation, period, {}) as source,
        household_subset(source, "uc_september", crossing) as subset,
    ):
        kept = getattr(simulation, SHARED_CALCULATIONS)
        small = simulation if subset.simulation is source else subset.simulation
        parts = []
        for key in keys:
            inputs = {
                PERIODS: np.where(subset.take(crossing), key[-1], subset.take(months))
            }
            with shared_calculation(small, period, inputs) as branch:
                parts.append(read(branch.populations[entity]).copy())
            if small is not simulation:
                # Move reusable branches out before household_subset releases
                # its temporary parent. Input edits invalidate both together.
                cache = getattr(small, SHARED_CALCULATIONS, {})
                for slot, saved in list(cache.items()):
                    if saved is branch:
                        _keep(kept, key, cache.pop(slot))
                        subset.keep_baselines = True
        if small is simulation:
            return tuple(parts)
        positions = getattr(small, WHOLE_POPULATION)[1][entity]
    return combine(positions, parts)


def period_total(benunit, period, amounts):
    """Annualise monthly amounts in the part being assessed.

    Where student income or a rate varies by month, a September branch
    must use just its own months. Leave other families' arithmetic alone.
    """
    person = benunit.members
    months = person(PERIODS, period)
    natural = calendar_periods(person, period)
    if natural is months:
        return amounts.sum(axis=0)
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


def september_amount(variable):
    """Run the ordinary formula once for households outside the subset."""

    def decorate(formula):
        @wraps(formula)
        def calculate(population, period, parameters):
            def ordinary():
                return formula(population, period, parameters)

            parts = september_parts(population, period, variable, ordinary)
            return ordinary() if parts is None else weighted_amount(*parts)

        return calculate

    return decorate


def weighted_amount(early, late):
    return np.where(
        early == late,
        early,
        (
            early.astype(float) * APRIL_TO_AUGUST
            + late.astype(float) * (12 - APRIL_TO_AUGUST)
        )
        / 12,
    )
