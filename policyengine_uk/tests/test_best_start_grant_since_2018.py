"""Best Start Grant in every year since it began (issue #3439).

SSI 2018/370: Pregnancy and Baby Payment (Schedule 2) for applications from 10
December 2018, Early Learning Payment (Schedule 3) from 25 April 2019 and
School Age Payment (Schedule 4) from 3 June 2019. The expected amounts come
from ``expected`` below, which works from calendar dates and shares no code
with the model.
"""

import datetime

import numpy as np
import pytest

from policyengine_uk import Simulation

# First child, later child, early learning, school age: SSI 2018/370 as made and
# as amended by SSI 2021/170, 2022/129, 2023/111, 2024/105, 2025/100, 2026/170.
AMOUNTS = {
    2017: (0, 0, 0, 0),
    2018: (600, 300, 0, 0),
    2019: (600, 300, 250, 250),
    2020: (600, 300, 250, 250),
    2021: (606, 303, 252.5, 252.5),
    2022: (642.35, 321.2, 267.65, 267.65),
    2023: (707.25, 353.65, 294.7, 294.7),
    2024: (754.65, 377.35, 314.45, 314.45),
    2025: (767.5, 383.75, 319.8, 319.8),
    2026: (796.65, 398.35, 331.95, 331.95),
}
BABY_OPENS = datetime.date(2018, 12, 10)
EARLY_LEARNING_OPENS = datetime.date(2019, 4, 25)
GRANT = "gov.social_security_scotland.best_start_grant"
ON_UC = {"universal_credit": 5_000}


def add_months(day, months):
    month = day.month - 1 + months
    return datetime.date(day.year + month // 12, month % 12 + 1, day.day)


def age_on(birth, day):
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))


def expected(year, births, has_benefit=True, maternity_grant=False):
    """The family's (pregnancy and baby, early learning, school age) payments,
    the last two as lists by child, from the children's dates of birth."""
    first, later, early, school = AMOUNTS[year]
    start, end = datetime.date(year, 4, 6), datetime.date(year + 1, 4, 6)
    applications = [max(birth, BABY_OPENS) for birth in births]
    babies = [
        start <= day < end and add_months(birth, 6) >= BABY_OPENS
        for birth, day in zip(births, applications)
    ]
    baby_payment = 0
    if any(babies) and not maternity_grant:
        day = min(a for a, baby in zip(applications, babies) if baby)
        older = any(
            not baby and birth < day and age_on(birth, day) < 16
            for birth, baby in zip(births, babies)
        )
        baby_payment = later * sum(babies) + (first - later) * (not older)
    early_learning = [
        early
        * (
            start <= max(add_months(birth, 24), EARLY_LEARNING_OPENS) < end
            and add_months(birth, 42) >= EARLY_LEARNING_OPENS
        )
        for birth in births
    ]
    # Born from 1 March five years before to the end of February.
    cohort = datetime.date(year - 5, 3, 1), datetime.date(year - 4, 3, 1)
    school_age = [school * (cohort[0] <= birth < cohort[1]) for birth in births]
    if not has_benefit:
        return 0, [0] * len(births), [0] * len(births)
    return baby_payment, early_learning, school_age


def simulate(year, families, region="SCOTLAND", reform=None, together=False):
    """``families`` is a list of (adult ages, births, benefit unit inputs, adult
    inputs), each in its own household unless ``together``."""
    snapshot = datetime.date(year, 10, 6)
    people, benunits, households = {}, {}, {}
    for f, (adults, births, inputs, adult_inputs) in enumerate(families):
        names = []
        for i, age in enumerate(adults):
            names.append(f"f{f}a{i}")
            people[names[-1]] = {"age": {year: age}}
            if i == 0:
                people[names[-1]].update(
                    {key: {year: value} for key, value in adult_inputs.items()}
                )
        for i, birth in enumerate(births):
            names.append(f"f{f}c{i}")
            people[names[-1]] = {
                "age": {year: age_on(birth, snapshot)},
                "date_of_birth": {year: int(birth.strftime("%Y%m%d"))},
            }
        benunits[f"b{f}"] = {
            "members": names,
            **{key: {year: value} for key, value in inputs.items()},
        }
        households[f"h{f}"] = {"members": names, "region": {year: region}}
    if together:
        households = {"h": {"members": list(people), "region": {year: region}}}
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, reform=reform)


def draw_families(year, count):
    rng = np.random.default_rng(year)
    snapshot = datetime.date(year, 10, 6)
    families = []
    for _ in range(count):
        adults = rng.integers(20, 60, rng.integers(1, 3)).tolist()
        births = []
        for _ in range(rng.integers(1, 5)):
            # Half the children are under six, where the grants fall.
            years = 6 if rng.random() < 0.5 else 17
            birth = snapshot - datetime.timedelta(
                days=int(rng.integers(0, 365 * years))
            )
            births.append(birth.replace(day=min(birth.day, 28)))
        inputs = {"universal_credit": float(rng.choice([0, 0.01, 4_000]))}
        for name in ("housing_benefit", "child_tax_credit", "working_tax_credit"):
            inputs[name] = 0
        for name in ("pension_credit", "income_support"):
            inputs[name] = 0
        reported = float(rng.choice([0, 0, 500]))
        families.append((adults, births, inputs, {"ssmg_reported": reported}))
    return families


@pytest.mark.parametrize("year", sorted(AMOUNTS))
def test_drawn_families(year):
    families = draw_families(year, 150)
    simulation = simulate(year, families)
    baby, early, school = [], [], []
    for adults, births, inputs, adult_inputs in families:
        # Only in 2018-19 can a report in Scotland be the older grant.
        grant = year <= 2018 and adult_inputs["ssmg_reported"] > 0
        payment, early_learning, school_age = expected(
            year, births, inputs["universal_credit"] > 0, grant
        )
        baby.append(payment)
        early += [0] * len(adults) + early_learning
        school += [0] * len(adults) + school_age
    for name, amounts in {
        "best_start_pregnancy_and_baby_payment": baby,
        "best_start_early_learning_payment": early,
        "best_start_school_age_payment": school,
    }.items():
        np.testing.assert_allclose(
            simulation.calculate(name, year), amounts, atol=0.01, err_msg=name
        )
    assert year < 2018 or max(baby) > 0


def test_lone_parent_with_three_children():
    # A baby, a child turning two and a child turning five. 2019-20: £300 + £250 +
    # £250. 2021-22: £303 + £252.50 x 2. 2023-24: £353.65 + £294.70 x 2.
    for year, total in {2019: 800, 2021: 808, 2023: 943.05}.items():
        births = [
            datetime.date(year, 6, 1),
            datetime.date(year - 2, 6, 1),
            datetime.date(year - 5, 6, 1),
        ]
        simulation = simulate(year, [([30], births, ON_UC, {})])
        np.testing.assert_allclose(
            simulation.calculate("best_start_grant", year), [total], atol=0.01
        )


def test_children_already_two_when_early_learning_opened():
    # Applications opened on 25 April 2019. The window ends six months after the
    # third birthday: 25 April 2019 for a child born on 25 October 2015. The last
    # child turns two on 6 April 2020, in the next year.
    births = [
        datetime.date(2015, 10, 24),
        datetime.date(2015, 10, 25),
        datetime.date(2017, 1, 1),
        datetime.date(2018, 4, 5),
        datetime.date(2018, 4, 6),
    ]
    families = [([30], [birth], ON_UC, {}) for birth in births]
    paid = {}
    for year in (2018, 2019, 2020):
        result = simulate(year, families).calculate(
            "best_start_early_learning_payment", year
        )
        paid[year] = result[1::2].tolist()
    assert paid == {
        2018: [0, 0, 0, 0, 0],
        2019: [0, 250, 250, 250, 0],
        2020: [0, 0, 0, 0, 250],
    }


def test_school_age_birth_dates_in_the_first_year():
    # Schedule 4 paragraph 2: a fifth birthday in 2019, or a fourth in January or
    # February 2019, so births from 1 March 2014 to 28 February 2015.
    births = [
        datetime.date(2014, 2, 28),
        datetime.date(2014, 3, 1),
        datetime.date(2015, 2, 28),
        datetime.date(2015, 3, 1),
    ]
    simulation = simulate(2019, [([30], births, ON_UC, {})])
    np.testing.assert_allclose(
        simulation.calculate("best_start_school_age_payment", 2019),
        [0, 0, 250, 250, 0],
    )


@pytest.mark.parametrize("year", [2018, 2019, 2023])
def test_pregnancy_in_each_kind_of_year(year):
    # 24 weeks pay. 23 don't. The second family has a child of five already.
    first, later = AMOUNTS[year][:2]
    child = [datetime.date(year - 5, 1, 1)]
    families = [
        ([30], [], ON_UC, {"best_start_pregnancy_weeks": 24}),
        ([30], child, ON_UC, {"best_start_pregnancy_weeks": 24}),
        ([30], [], ON_UC, {"best_start_pregnancy_weeks": 23}),
    ]
    np.testing.assert_allclose(
        simulate(year, families).calculate(
            "best_start_pregnancy_and_baby_payment", year
        ),
        [first, later, 0],
        atol=0.01,
    )


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND"])
def test_only_in_scotland(region):
    births = [datetime.date(2021, 6, 1), datetime.date(2019, 6, 1)]
    simulation = simulate(2021, [([30], births, ON_UC, {})], region=region)
    np.testing.assert_allclose(simulation.calculate("best_start_grant", 2021), 0)


def test_another_family_in_the_home_does_not_share_the_benefit():
    births = [datetime.date(2021, 6, 1), datetime.date(2019, 6, 1)]
    families = [
        ([30], births, {"universal_credit": 0, "housing_benefit": 0}, {}),
        ([50], births, ON_UC, {}),
    ]
    simulation = simulate(2021, families, together=True)
    # £303 for the baby, whose family has an older child, and £252.50.
    np.testing.assert_allclose(
        simulation.calculate("best_start_grant", 2021), [0, 555.50], atol=0.01
    )


def test_maternity_grant_reports_in_scotland_and_england():
    # From 2019-20 the report in Scotland is Best Start Grant, which the model
    # works out. In 2018-19 it is the older grant, and rules the new one out.
    births = [datetime.date(2018, 9, 1)]
    family = [([30], births, ON_UC, {"ssmg_reported": 500})]
    simulation = simulate(2018, family)
    np.testing.assert_allclose(simulation.calculate("ssmg", 2018), [500, 0])
    np.testing.assert_allclose(simulation.calculate("best_start_grant", 2018), [0])
    births = [datetime.date(2021, 9, 1)]
    family = [([30], births, ON_UC, {"ssmg_reported": 500})]
    simulation = simulate(2021, family)
    np.testing.assert_allclose(simulation.calculate("ssmg", 2021), [0, 0])
    np.testing.assert_allclose(simulation.calculate("best_start_grant", 2021), [606])
    simulation = simulate(2021, family, region="LONDON")
    np.testing.assert_allclose(simulation.calculate("ssmg", 2021), [500, 0])
    np.testing.assert_allclose(simulation.calculate("best_start_grant", 2021), [0])


def test_reforms_of_the_amounts():
    births = [datetime.date(2014, 6, 1)]
    path = f"{GRANT}.school_age_amount"
    reform = {path: {"2019": 400}}
    result = simulate(2019, [([30], births, ON_UC, {})], reform=reform)
    np.testing.assert_allclose(result.calculate("best_start_grant", 2019), [400])
    births = [datetime.date(2015, 6, 1)]
    result = simulate(2020, [([30], births, ON_UC, {})], reform=reform)
    np.testing.assert_allclose(result.calculate("best_start_grant", 2020), [250])
    births = [datetime.date(2021, 6, 1)]
    reform = {path: {"2026-04-06.2027-04-05": 400}}
    result = simulate(2026, [([30], births, ON_UC, {})], reform=reform)
    np.testing.assert_allclose(result.calculate("best_start_grant", 2026), [400])
