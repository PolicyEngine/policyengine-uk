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

import numpy as np
from policyengine_core.model_api import MONTHS_IN_YEAR, WEEKS_IN_YEAR

from policyengine_uk.utils.household_subset import (
    WHOLE_POPULATION,
    _drop,
    household_subset,
)
from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_by

DAYS_IN_WEEK = 7
QUARTERS_IN_YEAR = 4
AWARD = "universal_credit_pre_benefit_cap"


def split_year(benunit, period, parameters):
    """The maximum amount and award in pence in each assessment period, or
    None where the year isn't split or the reduction is an input."""
    from policyengine_uk.variables.gov.dwp.universal_credit.income.uc_income_reduction import (
        assessment_periods,
    )

    periods = assessment_periods(benunit, period, parameters)
    name = "uc_income_reduction"
    if periods is None or is_supplied_input(
        benunit, name, period, benunit(name, period)
    ):
        return None
    return periods


def award_for_the_year(benunit, period):
    """Whether the award before the benefit cap is an input, for the year."""
    return is_supplied_input(benunit, AWARD, period, benunit(AWARD, period))


def awarded_in_each_period(benunit, period, parameters):
    """For each of the year's twelve assessment periods, whether the family has
    an award of Universal Credit, or None where an award counts for the year."""
    periods = split_year(benunit, period, parameters)
    if periods is None:
        return None
    if award_for_the_year(benunit, period) or supplied_by(
        benunit, "universal_credit", period
    ):
        return None
    awarded = benunit(AWARD, period) > 0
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


def count_quarters_without(awarded):
    """How many of the year's four quarters have no assessment period with an
    award in them."""
    length = len(awarded) // QUARTERS_IN_YEAR
    return sum(
        (~np.logical_or.reduce(awarded[start : start + length])).astype(int)
        for start in range(0, len(awarded), length)
    )


def quarters_without_award(benunit, period, parameters):
    """How many quarters of the year leave Tax-Free Childcare open: Universal
    Credit must not be payable for any part of its three months (Childcare
    Payments Act 2014 s. 11(1) and (2)). None where an award counts for the
    year."""
    awarded = awarded_in_each_period(benunit, period, parameters)
    return None if awarded is None else count_quarters_without(awarded)


def awarded_between(awarded, year, first_day, last_day):
    """Whether an assessment period with an award, or the one after it,
    includes a day from ``first_day`` to ``last_day`` (YYYYMMDD numbers): the
    test for a grant that is paid once, on an application."""
    starts = [
        int(f"{_first_day(year, number):%Y%m%d}") for number in range(len(awarded) + 2)
    ]
    return np.logical_or.reduce(
        [
            on & (starts[number] <= last_day) & (first_day < starts[number + 2])
            for number, on in enumerate(awarded)
        ]
    )


def in_each_part_of_the_year(population, period, parameters, variable, concerns):
    """The people in a home where a family has an award and what income takes
    off it changed during the year, as for an award in only some months, and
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
    if awarded is None:
        return None
    periods = split_year(families, period, parameters)
    deductions = [maximum - award for maximum, award in periods]
    changes = np.logical_or.reduce([d != deductions[0] for d in deductions])
    people = person.household.any(
        families.project(changes & np.logical_or.reduce(awarded))
    )
    if not people.any():
        return None
    entity = population.entity
    concerned = concerns()
    if not entity.is_person:
        concerned = population.project(concerned)
    people = people & person.household.any(concerned)
    if not people.any():
        return None
    forgoes = "forgoes_universal_credit_for_tax_free_childcare"
    forgone = families(forgoes, period)
    parts = []
    with household_subset(simulation, "universal_credit_parts", people) as homes:
        kept = slice(None)
        if homes.person is not None:
            kept = getattr(homes.simulation, WHOLE_POPULATION)[1]["benunit"]
        for number, (maximum, award) in enumerate(periods):
            if number and all(
                np.array_equal(now, before)
                for now, before in zip((maximum, award), periods[number - 1])
            ):
                parts[-1][1] += 1
                continue
            branch = _with_award(
                homes.simulation,
                period,
                {
                    "uc_maximum_amount": maximum[kept] * MONTHS_IN_YEAR / 100,
                    "uc_income_reduction": (maximum - award)[kept]
                    * MONTHS_IN_YEAR
                    / 100,
                    forgoes: forgone[kept],
                },
            )
            try:
                members = branch.populations["person"]
                read = members if entity.is_person else getattr(members, entity.key)
                values = homes.expand(read(variable, period))
            finally:
                _drop([(homes.simulation, branch.branch_name)])
            if not entity.is_person:
                values = population.value_from_first_person(values)
            parts.append([number, 1, values])
    return people, [tuple(part) for part in parts]


def _with_award(simulation, period, inputs):
    name = "universal_credit_part"
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    branch = simulation.get_branch(name)
    for variable, values in inputs.items():
        branch.set_input(variable, period, values)
    return branch


def averaged_over_the_year(
    population, period, parameters, variable, amount, concerns=None
):
    """``amount``, the year's ``variable``, except in the homes that
    in_each_part_of_the_year finds: there, the amount in each part of the year
    by the part's share of the twelve assessment periods. Without ``concerns``
    they are the homes with an ``amount``: an award that only opens a payment
    gives one for the year."""
    found = in_each_part_of_the_year(
        population, period, parameters, variable, concerns or (lambda: amount > 0)
    )
    if found is None:
        return amount
    people, parts = found
    if not population.entity.is_person:
        people = population.any(people)
    average = sum(length * values for _, length, values in parts) / MONTHS_IN_YEAR
    return np.where(people, average, amount)
