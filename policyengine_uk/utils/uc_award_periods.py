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

DAYS_IN_WEEK = 7
QUARTERS_IN_YEAR = 4
# The halves of 2021-22, by the number uc_half_year_forgone gives them.
HALVES = (1, 2)
AWARD = "universal_credit_pre_benefit_cap"
OLD_ENOUGH = "has_attained_state_pension_credit_qualifying_age"
# Left out of the question whether a couple has a pension-age reduction to lose:
# awards that they don't have on Universal Credit, and what only takes from it.
LEFT_OUT = (
    AWARD,
    "pension_credit",
    "income_support",
    "claimant_or_partner_esa_income",
    "esa_income",
    "tax_credits",
    "child_tax_credit",
    "working_tax_credit",
    "housing_benefit",
    "housing_benefit_pre_benefit_cap",
    "housing_benefit_benefit_cap_reduction",
    "council_tax_reduction_non_dep_deductions",
    "in_receipt_of_guarantee_credit",
    "in_receipt_of_savings_credit_only",
)


def in_half(number, half):
    """Whether assessment period ``number`` of the year, from 0, is in ``half``
    of it, one of HALVES. ``half`` can be an array over families."""
    return half == 1 + number * len(HALVES) // MONTHS_IN_YEAR


def split_year(benunit, period, parameters):
    """The maximum amount and award in pence in each assessment period, or
    None where the year isn't split or the award is an input. A half of the year
    that the family forgoes (uc_half_year_forgone) has no award."""
    from policyengine_uk.variables.gov.dwp.universal_credit.income.uc_income_reduction import (
        assessment_periods,
    )

    periods = assessment_periods(benunit, period, parameters)
    if periods is None:
        return None
    forgone = benunit("uc_half_year_forgone", period)
    return [
        (maximum, np.where(in_half(number, forgone), 0, award))
        for number, (maximum, award) in enumerate(periods)
    ]


def has_a_reduction_of_another_years_scheme(benunit, period, parameters):
    """Families in a home in Oxford where a family with somebody of working age
    claims Council Tax Reduction, in the years before the model holds the council's
    scheme (oxford.council_tax_reduction.universal_credit.in_effect).

    The model gives those years the bands of 2025-26: the whole bill up to £500 a
    week, where the council's own for 2021-22 stopped at £142.99 and paid nothing
    from £403. By the month, an award that falls would move the family up a band
    that the council didn't have, so the year stays as one, as in other years."""
    from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
        is_oxford_area,
    )

    household = benunit.household
    oxford = is_oxford_area(
        household("local_authority", period), household("country", period)
    ) & (household("council_tax", period) > 0)
    scheme = parameters(period).gov.local_authorities.oxford.council_tax_reduction
    if not oxford.any() or scheme.universal_credit.in_effect:
        return np.zeros(benunit.count, dtype=bool)
    person = benunit.members
    applicant = person("is_council_tax_reduction_applicant_or_partner", period)
    claims = (
        benunit("council_tax_reduction_claimant_benunit", period)
        & benunit("would_claim_council_tax_reduction", period)
        & benunit.any(applicant & ~person(OLD_ENOUGH, period))
    )
    return oxford & benunit.any(person.household.any(benunit.project(claims)))


def ends_a_reduction_the_model_cannot_replace(benunit, period, awarded):
    """Couples in England with one partner over pension age, whose award for
    some months would end their pension-age Council Tax Reduction where the model
    neither simulates the council's working-age scheme nor has a reported
    reduction (council_tax_benefit_reported) to put in its place.

    What the couple gets in those months isn't known, so the year stays as one,
    as in other years. ``awarded`` says for each assessment period who has an
    award."""
    from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
        is_supported_scheme,
    )

    some_months = np.logical_or.reduce(awarded) & ~np.logical_and.reduce(awarded)
    if not some_months.any():
        return some_months
    person = benunit.members
    old = person(OLD_ENOUGH, period)
    adult = person("is_claimant_or_partner", period)
    couples = some_months & benunit.any(adult & old) & benunit.any(adult & ~old)
    country = benunit.household("country", period)
    couples &= country == country.possible_values.ENGLAND
    couples &= ~is_supported_scheme(
        country, couples & False, benunit.household("local_authority", period)
    )
    couples &= benunit("council_tax_benefit_reported", period) == 0
    if not couples.any():
        return couples
    # Whether there is a reduction to end, on the couple's own pay and pensions.
    # Another benefit's test can ask this from inside a long chain of calls, so the
    # home's other benefits aren't worked out. Without them the reduction can only
    # be higher: a couple may keep the whole year for nothing, but none is missed.
    simulation = benunit.simulation
    people = person.household.any(benunit.project(couples))
    with household_subset(simulation, "pension_age_reduction", people) as homes:
        members = homes.simulation.populations["person"]
        nothing = np.zeros(members.benunit.count)
        branch = _branch_with(
            homes.simulation,
            period,
            {
                **{variable: nothing for variable in LEFT_OUT},
                "is_cared_for_by_carer_benefit_recipient": np.zeros(
                    members.count, dtype=bool
                ),
            },
        )
        try:
            members = branch.populations["person"]
            # Income tax first, since it is itself a long chain.
            members("legacy_means_test_deducted_income_tax", period)
            reduction = homes.expand(members.benunit("council_tax_benefit", period))
        finally:
            _drop([(homes.simulation, branch.branch_name)])
    return couples & (benunit.max(reduction) > 0)


def awarded_in_each_period(benunit, period, parameters):
    """For each of the year's twelve assessment periods, whether the family has
    an award of Universal Credit, or None where an award counts for the year."""
    periods = split_year(benunit, period, parameters)
    if periods is None:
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


def paid_after(awarded):
    """For each assessment period, whether Best Start Foods follow from an award
    in one of the two periods before it (SSI 2019/193 reg. 10(2): the most
    recent complete one, or the one before that). The family is taken to have
    had the year's first award before the year too."""
    before = [awarded[0], awarded[0], *awarded]
    return [before[number] | before[number + 1] for number in range(len(awarded))]


def quarters_without_award(benunit, period, parameters):
    """How many quarters of the year leave Tax-Free Childcare open: Universal
    Credit must not be payable for any part of its three months (Childcare
    Payments Act 2014 s. 11(1) and (2)). None where an award counts for the
    year."""
    awarded = awarded_in_each_period(benunit, period, parameters)
    return None if awarded is None else count_quarters_without(awarded)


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
    if awarded is None:
        return None
    periods = split_year(families, period, parameters)
    changes = np.logical_or.reduce(
        [
            (maximum != periods[0][0]) | (award != periods[0][1])
            for maximum, award in periods
        ]
    )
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
    forgoes, half = (
        "forgoes_universal_credit_for_tax_free_childcare",
        "uc_half_year_forgone",
    )
    all_year, one_half = families(forgoes, period), families(half, period)
    nobody = np.zeros(families.count, dtype=int)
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
            branch = _branch_with(
                homes.simulation,
                period,
                {
                    "uc_maximum_amount": maximum[kept] * MONTHS_IN_YEAR / 100,
                    "uc_income_reduction": (maximum - award)[kept]
                    * MONTHS_IN_YEAR
                    / 100,
                    forgoes: (all_year | in_half(number, one_half))[kept],
                    half: nobody[kept],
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


def _branch_with(simulation, period, inputs):
    name = "universal_credit_part"
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    branch = simulation.get_branch(name)
    for variable, values in inputs.items():
        branch.set_input(variable, period, values)
    return branch


def received_in_each_period(benunit, period, parameters, names):
    """For each assessment period, whether the family receives one of the
    benefits ``names``. That is the whole year, except where an award of
    Universal Credit in the home, its own or a carer's, opens or ends the
    benefit for some months. Only Scotland's payments ask."""
    country = benunit.household("country", period)
    in_scotland = country == country.possible_values.SCOTLAND
    # A carer's award moves Pension Credit, Income Support and income-related
    # ESA; any award in the home can move Housing Benefit.
    carer = benunit("uc_carer_element", period) > 0
    beside_carer = benunit.any(benunit.members.household.any(benunit.project(carer)))
    received = [np.zeros(benunit.count, dtype=bool) for _ in range(MONTHS_IN_YEAR)]
    for name in names:
        paid = in_scotland & (benunit(name, period) > 0)
        found = in_each_part_of_the_year(
            benunit,
            period,
            parameters,
            name,
            lambda paid=paid, name=name: (
                paid & (beside_carer | (name == "housing_benefit"))
            ),
        )
        people, parts = found or (None, [(0, MONTHS_IN_YEAR, None)])
        for start, length, values in parts:
            on = paid
            if people is not None:
                on = np.where(benunit.any(people), values > 0, paid)
            for number in range(start, start + length):
                received[number] = received[number] | on
    return received


def beside_a_carer(population, period, values):
    """Who has ``values`` for the year in a home where a family's Universal Credit
    has the carer element. That award ends the severe disability addition or
    premium of the person cared for, and so moves what reads Pension Credit,
    Income Support or income-related ESA. An award that only opens something for
    some months gives a value for the year too."""
    families = population.simulation.populations["benunit"]
    carer = families.project(families("uc_carer_element", period) > 0)
    beside = families.members.household.any(carer)
    if not population.entity.is_person:
        beside = population.any(beside)
    return (values > 0) & beside


def in_assessment_period(population, period, parameters, variable, values, number):
    """``values``, the year's ``variable``, except beside a carer
    (beside_a_carer) in the homes that in_each_part_of_the_year finds: there, the
    value in assessment period ``number`` of the year, from 0."""
    found = in_each_part_of_the_year(
        population,
        period,
        parameters,
        variable,
        lambda: beside_a_carer(population, period, values),
    )
    if found is None:
        return values
    people, parts = found
    if not population.entity.is_person:
        people = population.any(people)
    then = next(now for first, length, now in parts if first <= number < first + length)
    return np.where(people, then, values)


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
