"""Universal Credit awards that cover only some months of a year.

In 2021-22 the £20 uplift ended in October and the lower taper began in
November, so a family can have an award in some of the year's assessment
periods and none in the others. A payment that such an award opens or closes
is due by the week, the term or the day, not for the whole year. These helpers
say when the family has an award, and work out a payment in each part of the
year with that part's award.

An award that the user enters, or one of a year whose rules stay the same,
counts for the whole year: the helpers then return None, or the amount for the
year.
"""

import datetime
from contextlib import contextmanager

import numpy as np
from policyengine_core.model_api import MONTHS_IN_YEAR, WEEKS_IN_YEAR, max_, where

from policyengine_uk.utils.household_subset import (
    WHOLE_POPULATION,
    _drop,
    household_subset,
)
from policyengine_uk.utils.uc_assessment_periods import (
    FIRST_YEAR,
    assessment_period_values,
    award_is_entered,
    maximum_amount_lost_in_first_period,
    pence,
    rise_since_last_year,
)

DAYS_IN_WEEK = 7
# Benefits that an award could move only through its carer element, and homes with
# one have a single test for the year (uc_counts_the_whole_year).
UNMOVED = (
    "pension_credit",
    "income_support",
    "claimant_or_partner_esa_income",
    "claimant_or_partner_jsa_income",
    "child_tax_credit",
    "working_tax_credit",
)


def award_in_each_period(benunit, period, parameters):
    """The maximum amount and the award that income leaves of it in each of the
    year's twelve assessment periods, as pairs in whole pence, or None in a year
    whose rules and maximum amount stay the same throughout, in one before the
    model has them, and where the award is an input.

    The earnings, the deduction and the maximum amount are each rounded to the
    penny before the next step, so a period in which income reaches the
    maximum amount leaves exactly nothing.
    """
    if period.start.year < FIRST_YEAR:
        return None
    p = parameters(period).gov.dwp.universal_credit
    increase = p.standard_allowance.temporary_increase
    rates = assessment_period_values(
        benunit, period, p.means_test.reduction_rate, "means_test.reduction_rate"
    )
    if len(set(rates)) == 1 and increase.months in (0, MONTHS_IN_YEAR):
        return None
    if award_is_entered(benunit, period):
        return None

    def allowances(name):
        annual, path = p.means_test.work_allowance[name], f"work_allowance.{name}"
        path = f"means_test.{path}"
        first, *others = assessment_period_values(benunit, period, annual, path)
        return [first - rise_since_last_year(period, annual, path), *others]

    earned = pence(
        benunit("uc_earned_income_before_work_allowance", period) / MONTHS_IN_YEAR
    )
    unearned = pence(benunit("uc_unearned_income", period) / MONTHS_IN_YEAR)
    has_allowance = benunit("is_uc_work_allowance_eligible", period)
    housing = benunit("uc_housing_costs_element", period) > 0
    # The uplift is in the first periods only, as in uc_standard_allowance.
    maximum = np.asarray(benunit("uc_maximum_amount", period), dtype=float)
    uplift = np.minimum(maximum, increase.amount * increase.months)
    lost = maximum_amount_lost_in_first_period(benunit, period, parameters)
    periods = []
    for number, (rate, with_housing, without_housing) in enumerate(
        zip(rates, allowances("with_housing"), allowances("without_housing"))
    ):
        most = (maximum - uplift) / MONTHS_IN_YEAR - (lost if number == 0 else 0)
        if number < increase.months:
            most = most + uplift / increase.months
        most = pence(max_(most, 0))
        allowance = has_allowance * where(housing, with_housing, without_housing)
        counted = max_(earned - pence(allowance), 0).astype(np.int64)
        # Whole numbers throughout, so that 55% of 2,323.10, or 1,277.705, is
        # 1,277.71 and never a hair below the half penny.
        taper = (2 * counted * round(float(rate) * 1_000_000) + 1_000_000) // 2_000_000
        periods.append((most, max_(most - taper - unearned, 0)))
    return periods


def split_year(benunit, period, parameters):
    """award_in_each_period, but with a twelfth of the year's own test in each
    period for the homes of uc_counts_the_whole_year."""
    periods = award_in_each_period(benunit, period, parameters)
    if periods is None:
        return None
    whole = benunit("uc_counts_the_whole_year", period)
    maximum = benunit("uc_maximum_amount", period)
    award = maximum - benunit("uc_income_reduction", period)
    return [
        (
            where(whole, maximum * 100 / MONTHS_IN_YEAR, most),
            where(whole, award * 100 / MONTHS_IN_YEAR, left),
        )
        for most, left in periods
    ]


def awarded_in_each_period(benunit, period, parameters):
    """For each of the year's twelve assessment periods, whether the family has
    an award of Universal Credit, or None where an award counts for the year."""
    periods = split_year(benunit, period, parameters)
    if periods is None:
        return None
    awarded = benunit("universal_credit_pre_benefit_cap", period) > 0
    return [awarded & (award > 0) for _, award in periods]


def _first_day(year, number):
    """The day on which assessment period ``number`` of the year starts."""
    return datetime.date(year + (number + 3) // 12, (number + 3) % 12 + 1, 6)


def weeks_with_award(awarded, year):
    """The weeks of the year with a day in an award, for a payment by the week.

    A week is seven days, counted from the first day of each run of awards, as
    from the day a family applies."""
    weeks = np.zeros(len(awarded[0]))
    run = np.zeros(len(awarded[0]))
    for number, on in enumerate(awarded):
        length = (_first_day(year, number + 1) - _first_day(year, number)).days
        weeks += on * (
            np.ceil((run + length) / DAYS_IN_WEEK) - np.ceil(run / DAYS_IN_WEEK)
        )
        run = np.where(on, run + length, 0)
    return np.minimum(weeks, WEEKS_IN_YEAR)


def paid_after(awarded):
    """For each assessment period, whether Best Start Foods follow from an award
    in one of the two periods before it (SSI 2019/193 reg. 10(2): the most
    recent complete one, or the one before that). The family is taken to have
    had the year's first award before the year too."""
    before = [awarded[0], awarded[0], *awarded]
    return [before[number] | before[number + 1] for number in range(len(awarded))]


def awarded_between(awarded, year, first_day, last_day, after=1):
    """Whether an assessment period with an award, or one of the ``after`` that
    follow it, includes a day from ``first_day`` to ``last_day`` (YYYYMMDD
    numbers): the test for a grant that is paid once, on an application."""
    starts = [
        int(f"{_first_day(year, number):%Y%m%d}")
        for number in range(len(awarded) + after + 1)
    ]
    return np.logical_or.reduce(
        [
            on & (starts[number] <= last_day) & (first_day < starts[number + after + 1])
            for number, on in enumerate(awarded)
        ]
    )


@contextmanager
def branch_without_carers(simulation, name, period, inputs):
    """A branch of ``simulation`` with ``inputs``, dropped when the block ends.
    Nobody's Universal Credit there has the carer element, since a home where it
    has keeps one test for the year. So the branch keeps the values of the benefits
    that an award could move only through that element (UNMOVED), where they are
    worked out already: an input drops every value worked out after it was first
    read. That also keeps the calls from going round those benefits again."""
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    branch = simulation.get_branch(name)
    try:
        for variable, values in inputs.items():
            branch.set_input(variable, period, values)
        people = branch.populations["person"].count
        held = {"has_uc_award_with_carer_element": np.zeros(people, dtype=bool)}
        for benefit in UNMOVED:
            values = simulation.get_array(benefit, period)
            if values is not None:
                held[benefit] = values.copy()
        # Nor does an award open Housing Benefit for a family that can't have it.
        eligible = simulation.get_array("housing_benefit_eligible", period)
        if eligible is not None and not eligible.any():
            held["housing_benefit"] = np.zeros(len(eligible))
        for variable, values in held.items():
            branch.get_holder(variable).put_in_cache(
                values, period, branch.branch_name, derived=True
            )
        yield branch
    finally:
        _drop([(simulation, name)])


def in_each_part_of_the_year(population, period, parameters, variable, concerns):
    """The people in a home where a family has an award that changed during the
    year, in what income takes off it or only when the uplift ended, and
    ``variable`` there in each part of the year with one award:
    ``(people, [(first period, number of periods, values), ...])``, or None
    where there are no such homes. ``people`` is an array over people and the
    values are one for each member of ``population``. Only homes with a member
    of ``population`` for whom ``concerns()`` is true count: those where the
    award can move ``variable``.

    Each part is worked out in a branch holding only those homes, with the
    part's maximum amount and award as if they lasted all year."""
    simulation = population.simulation
    person = simulation.populations["person"]
    families = simulation.populations["benunit"]
    awarded = awarded_in_each_period(families, period, parameters)
    if awarded is None or not np.any(awarded):
        return None
    periods = split_year(families, period, parameters)
    changes = np.logical_or.reduce([award != periods[0][1] for _, award in periods])
    concerned = concerns()
    if not population.entity.is_person:
        concerned = population.project(concerned)
    people = person.household.any(
        families.project(changes & np.logical_or.reduce(awarded))
    ) & person.household.any(concerned)
    if not people.any():
        return None
    forgoes = "forgoes_universal_credit_for_tax_free_childcare"
    choice = families(forgoes, period)
    parts = []
    with household_subset(simulation, "universal_credit_parts", people) as homes:
        kept = slice(None)
        if homes.person is not None:
            kept = getattr(homes.simulation, WHOLE_POPULATION)[1]["benunit"]
        for number, (maximum, award) in enumerate(periods):
            if number and all(
                np.array_equal(now[kept], before[kept])
                for now, before in zip((maximum, award), periods[number - 1])
            ):
                parts[-1][1] += 1
                continue
            steps = {
                "uc_maximum_amount": maximum[kept] * MONTHS_IN_YEAR / 100,
                "uc_income_reduction": (maximum - award)[kept] * MONTHS_IN_YEAR / 100,
                forgoes: choice[kept],
            }
            name = "universal_credit_part"
            with branch_without_carers(homes.simulation, name, period, steps) as branch:
                read = branch.populations["person"]
                if not population.entity.is_person:
                    read = getattr(read, population.entity.key)
                values = homes.expand(read(variable, period))
            if not population.entity.is_person:
                values = population.value_from_first_person(values)
            parts.append([number, 1, values])
    return people, [tuple(part) for part in parts]


def averaged_over_the_year(population, period, parameters, variable, amount, concerns):
    """``amount``, the year's ``variable``, except in the homes that
    in_each_part_of_the_year finds: there, the amount in each part of the year
    by the part's share of the twelve assessment periods."""
    found = in_each_part_of_the_year(population, period, parameters, variable, concerns)
    if found is None:
        return amount
    people, parts = found
    if not population.entity.is_person:
        people = population.any(people)
    average = sum(length * values for _, length, values in parts) / MONTHS_IN_YEAR
    return np.where(people, average, amount)
