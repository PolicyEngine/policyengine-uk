"""Young Carer Grant: facts that differ only by when they happened.

SSI 2019/324: regulation 5 (208 hours in 13 weeks, with care in at least ten of
them), regulation 7(2) (an open claim for a carer benefit), regulation 7(3) (a
year between applications), regulation 7(4) and (5) (one grant for one person
cared for) and regulation 7(6) (the most grants that one carer can have).
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

AMOUNT = {
    2019: 300,
    2020: 305.10,
    2021: 308.15,
    2022: 326.65,
    2023: 359.65,
    2024: 383.75,
    2025: 390.25,
    2026: 405.10,
}


def simulate(families):
    """Each family is a list of people, each with their inputs by year."""
    people, benunits, homes = {}, {}, {}
    for f, members in enumerate(families):
        names = [f"f{f}p{i}" for i in range(len(members))]
        people.update(zip(names, members))
        benunits[f"b{f}"] = {"members": names}
        years = members[0]["age"]
        homes[f"h{f}"] = {
            "members": names,
            "region": {year: "SCOTLAND" for year in years},
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": homes}
    )


def carer(year=2026, age=18, hours=21, **inputs):
    values = {"age": age, "care_hours": hours, **inputs}
    return {name: {year: value} for name, value in values.items()}


def test_273_hours_in_nine_weeks_or_in_thirteen():
    # 273 hours are 21 a week over 13 weeks. Regulation 5(2)(b) needs care in ten.
    families = [
        [carer()],
        [carer(young_carer_grant_care_weeks=13)],
        [carer(young_carer_grant_care_weeks=10)],
        [carer(young_carer_grant_care_weeks=9)],
    ]
    np.testing.assert_allclose(
        simulate(families).calculate("young_carer_grant", 2026),
        [405.10, 405.10, 405.10, 0],
        atol=0.01,
    )


def test_an_open_claim_for_a_carer_benefit():
    # Regulation 7(2). At 21 hours a week no carer benefit can be awarded. Once the
    # claim is refused, the carer can have the grant.
    families = [
        [carer()],
        [carer(young_carer_grant_carer_benefit_bar="CLEAR")],
        [carer(young_carer_grant_carer_benefit_bar="CLAIM")],
    ]
    np.testing.assert_allclose(
        simulate(families).calculate("young_carer_grant", 2026),
        [405.10, 405.10, 0],
        atol=0.01,
    )


@pytest.mark.parametrize("months", [0, 0.25, 0.5, 0.88])
@pytest.mark.parametrize(
    "first_year, grants, total",
    [
        # Aged 16, 17 and 18, then 19, which counts from 16 November 2025.
        (2023, 4, 359.65 + 383.75 + 390.25 + 405.10),
        (2022, 4, 326.65 + 359.65 + 383.75 + 390.25),
        # The limit was 19 when these carers reached it: three grants.
        (2021, 3, 308.15 + 326.65 + 359.65),
        (2020, 3, 305.10 + 308.15 + 326.65),
    ],
)
def test_a_grant_each_year_keeps_a_year_between_applications(
    first_year, grants, total, months
):
    # Someone who applies each 6 October leaves a year between applications
    # (regulation 7(3)) and can't pass the limit in regulation 7(6): three grants
    # before 16 November 2025 and four since. A carer aged 19 in 2025 waits for
    # their fourth until that day (SSI 2025/340).
    years = [y for y in range(first_year - 1, first_year + 5) if y <= 2026]
    person = {
        "age": {y: 16 + months + y - first_year for y in years},
        "care_hours": {y: 21 for y in years},
    }
    simulation = simulate([[person]])
    paid = [simulation.calculate("young_carer_grant", y)[0] for y in years]
    assert sum(amount > 0 for amount in paid) == grants
    assert sum(paid) == pytest.approx(total, abs=0.05)


def test_thirteen_weeks_across_two_tax_years():
    # Three hours a day from 1 February to 2 May 2026 are 273 hours in 13 weeks.
    # The 64 days to 5 April give 192 hours, short of 208, so 2025-26 has no grant.
    # An application on 3 May 2026 is paid once, at the rate for 2026-27.
    person = {
        "age": {2025: 17, 2026: 18},
        "care_hours": {2025: 192 / 13, 2026: 21},
        "young_carer_grant_care_weeks": {2025: 10, 2026: 13},
    }
    simulation = simulate([[person]])
    paid = [simulation.calculate("young_carer_grant", y)[0] for y in (2025, 2026)]
    np.testing.assert_allclose(paid, [0, 405.10], atol=0.01)


@pytest.mark.parametrize("ages", [(18, 16), (19, 17, 16), (16, 19, 18, 17)])
def test_siblings_who_care_for_the_same_parent(ages):
    # Regulation 7(4) and (5): one grant, however many of them care.
    parent = {"age": {2026: 45}}
    paid = simulate([[parent, *(carer(age=age) for age in ages)]]).calculate(
        "young_carer_grant", 2026
    )
    expected = [0, *(405.10 * (age == max(ages)) for age in ages)]
    np.testing.assert_allclose(paid, expected, atol=0.01)


def test_siblings_in_families_of_their_own():
    # The same home, with the two oldest in benefit units of their own.
    people = {
        "parent": {"age": {2026: 45}},
        "a": carer(age=19),
        "b": carer(age=18),
        "c": carer(age=16),
    }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {
                "one": {"members": ["parent", "c"]},
                "two": {"members": ["a"]},
                "three": {"members": ["b"]},
            },
            "households": {
                "home": {"members": list(people), "region": {2026: "SCOTLAND"}}
            },
        }
    )
    paid = simulation.calculate("young_carer_grant", 2026)
    np.testing.assert_allclose(paid, [0, 405.10, 0, 0], atol=0.01)


@pytest.mark.parametrize("year", [2019, 2020, 2025, 2026])
def test_birthdays_around_the_two_opening_dates(year):
    # Under 19 on 21 October 2019 and on 6 October 2020; under 20 on 16 November
    # 2025 and on 6 October 2026.
    limit, days = {2019: (19, 15), 2020: (19, 0), 2025: (20, 41), 2026: (20, 0)}[year]
    offsets = np.array([-60, -5, 5, 60])
    ages = limit - (days - offsets) / 365
    families = [[carer(year, float(age))] for age in ages]
    np.testing.assert_allclose(
        simulate(families).calculate("young_carer_grant", year),
        np.where(offsets < 0, AMOUNT[year], 0),
        atol=0.01,
    )


def test_last_grant_six_months_before_the_year_of_the_upper_age():
    # An application in February 2026 allows the next in February 2027. A carer
    # still under 20 then has the year's grant. One who turns 20 in January 2027
    # has none in 2026-27, which the entry of 0 gives.
    parent = {"age": {2026: 45}}
    totals = [
        simulate([[parent, person]]).calculate("household_benefits", 2026)[0]
        for person in (
            carer(age=19.5),
            carer(age=19.75, young_carer_grant=0),
            carer(age=19.75, hours=0),
        )
    ]
    assert totals[0] - totals[2] == pytest.approx(405.10, abs=0.02)
    assert totals[1] == pytest.approx(totals[2], abs=0.01)


def test_entered_dates_of_birth_around_the_two_opening_dates():
    # SSI 2019/324 regs 1, 4(1), 5(2) and 12(1) as made: applications opened on
    # 21 October 2019 for carers aged at least 16 and under 19 on the application
    # day, with 208 hours over 13 weeks (16 a week), paying £300. Under the Age of
    # Legal Capacity (Scotland) Act 1991 s.6(1), age 19 is attained at the start of
    # the 19th birthday: born 20 or 21 October 2000 is already 19 on 21 October 2019
    # (£0); born 22 October 2000 is still 18 on 21 October 2019 (£300).
    families_2019 = [
        [carer(2019, age=18, hours=16, date_of_birth=born)]
        for born in (20001020, 20001021, 20001022)
    ]
    np.testing.assert_allclose(
        simulate(families_2019).calculate("young_carer_grant", 2019),
        [0, 0, 300],
        atol=0.01,
    )
    # SSI 2025/340 regs 1(3) and 2(2) raised the upper age in reg 4(1) from 19 to 20
    # on 16 November 2025; SSI 2025/100 reg 6 set reg 12(1) to £390.25 from 1 April
    # 2025. Carers born in November 2005 were already 19 from 6 April to 15 November
    # 2025, so could not qualify before 16 November 2025. Born 15 or 16 November 2005
    # is already 20 on 16 November 2025 (£0); born 17 November 2005 is still 19 on
    # 16 November 2025 (£390.25).
    families_2025 = [
        [carer(2025, age=19, hours=16, date_of_birth=born)]
        for born in (20051115, 20051116, 20051117)
    ]
    np.testing.assert_allclose(
        simulate(families_2025).calculate("young_carer_grant", 2025),
        [0, 0, 390.25],
        atol=0.01,
    )


def test_months_since_last_birthday_around_the_two_opening_dates():
    # On the model's 6th-of-the-month grid, 20, 21 and 22 October 2000 lie 14, 15
    # and 16 days into the 31-day month from 6 October to 6 November 2000, so
    # 11 + 17/31, 11 + 16/31 and 11 + 15/31 grid months before 6 October 2019.
    # 15, 16 and 17 November 2005 lie 9, 10 and 11 days into the 30-day month from
    # 6 November to 6 December 2005, so 10 + 21/30, 10 + 20/30 and 10 + 19/30 grid
    # months before 6 October 2025. Whole months (only the 6th of a month), coarse
    # decimals such as 11.5 or 10.7, or 12 * days / 365 (which shifts 21 October
    # 2000 and 16 November 2005 a day later because calendar months vary in length)
    # are not exact enough to separate adjacent days; exact grid months in float32
    # are. Hand-worked statutory awards: [£0, £0, £300] and [£0, £0, £390.25].
    families_2019 = [
        [carer(2019, age=18, hours=16, months_since_last_birthday=11 + rest / 31)]
        for rest in (17, 16, 15)
    ]
    np.testing.assert_allclose(
        simulate(families_2019).calculate("young_carer_grant", 2019),
        [0, 0, 300],
        atol=0.01,
    )
    families_2025 = [
        [carer(2025, age=19, hours=16, months_since_last_birthday=10 + rest / 30)]
        for rest in (21, 20, 19)
    ]
    np.testing.assert_allclose(
        simulate(families_2025).calculate("young_carer_grant", 2025),
        [0, 0, 390.25],
        atol=0.01,
    )


def test_same_age_without_an_entered_birthday():
    # Without an entered birthday, whole age 18 in 2019-20 and whole age 19 in
    # 2025-26 keep the mid-year default (6 April, under 19 on 21 October 2019 and
    # under 20 on 16 November 2025): £300 and £390.25. Fractional ages right on the
    # days-to-opening boundary without an entered birthday stay £0 too.
    np.testing.assert_allclose(
        simulate(
            [
                [carer(2019, age=18, hours=16)],
                [carer(2019, age=19 - 15 / 365, hours=16)],
            ]
        ).calculate("young_carer_grant", 2019),
        [300, 0],
        atol=0.01,
    )
    np.testing.assert_allclose(
        simulate(
            [
                [carer(2025, age=19, hours=16)],
                [carer(2025, age=20 - 41 / 365, hours=16)],
            ]
        ).calculate("young_carer_grant", 2025),
        [390.25, 0],
        atol=0.01,
    )


def test_born_on_29_february():
    # SSI 2019/324 reg 4(2): in a non-leap year, a 29 February birthday is taken to
    # be 28 February.
    # - Born 29 February 2000 in 2019-20: turned 19 on 28 February 2019, so aged 19
    #   when applications opened on 21 October 2019 -> £0.
    # - Born 29 February 2004 in 2022-23: aged 18 until 28 February 2023. With the
    #   last application on 1 December 2021, eligible for the 2022-23 grant of
    #   £326.65 (SSI 2022/129 reg 9(2)) -> £326.65.
    # - Born 29 February 2004 in 2025-26: turned 20 on 29 February 2024, aged 21 on
    #   6 October and 16 November 2025 -> £0.
    # - Born 29 February 2008 in 2025-26: turned 17 on 28 February 2025, aged 17
    #   and 18 from 28 February 2026, so at least 16 and under 20 all year -> £390.25.
    np.testing.assert_allclose(
        simulate([[carer(2019, age=19, hours=16, date_of_birth=20000229)]]).calculate(
            "young_carer_grant", 2019
        ),
        [0],
        atol=0.01,
    )
    np.testing.assert_allclose(
        simulate(
            [
                [
                    carer(
                        2022,
                        age=18,
                        hours=16,
                        date_of_birth=20040229,
                        young_carer_grant_last_application=20211201,
                    )
                ]
            ]
        ).calculate("young_carer_grant", 2022),
        [326.65],
        atol=0.01,
    )
    np.testing.assert_allclose(
        simulate(
            [
                [carer(2025, age=21, hours=16, date_of_birth=20040229)],
                [carer(2025, age=17, hours=16, date_of_birth=20080229)],
            ]
        ).calculate("young_carer_grant", 2025),
        [0, 390.25],
        atol=0.01,
    )


def test_lower_age_of_sixteen_with_entered_birthday():
    # SSI 2019/324 reg 4(1): aged at least 16 on the application day, attained at
    # the start of the 16th birthday (1991 c.50 s.6(1)).
    # - 2019-20: born 6 October 2003 is 16 on 6 October and 21 October 2019 (£300);
    #   born 6 April 2004 turns 16 on 6 April 2020, after 2019-20 ends (£0).
    # - 2025-26: born 6 October 2009 is 16 from 6 October 2025 (£390.25); born
    #   6 April 2010 turns 16 on 6 April 2026, after 2025-26 ends (£0).
    np.testing.assert_allclose(
        simulate(
            [
                [carer(2019, age=16, hours=16, date_of_birth=20031006)],
                [carer(2019, age=15, hours=16, date_of_birth=20040406)],
                [carer(2019, age=16, hours=16, months_since_last_birthday=0)],
            ]
        ).calculate("young_carer_grant", 2019),
        [300, 0, 300],
        atol=0.01,
    )
    np.testing.assert_allclose(
        simulate(
            [
                [carer(2025, age=16, hours=16, date_of_birth=20091006)],
                [carer(2025, age=15, hours=16, date_of_birth=20100406)],
                [carer(2025, age=16, hours=16, months_since_last_birthday=0)],
            ]
        ).calculate("young_carer_grant", 2025),
        [390.25, 0, 390.25],
        atol=0.01,
    )


def test_year_without_an_opening_date_2022_23():
    # In 2022-23 the grant was open all year, at £326.65 for applications until
    # 31 March 2023 (SSI 2022/129 reg 9(2); SSI 2023/111 reg 12(2) from then on), for
    # carers aged at least 16 and under 19 (reg 4(1) as made). Someone born on
    # 20 October 2003 was 18 from 6 April to 19 October 2022 and could apply before
    # turning 19 if the last application was a year earlier, here on 1 June 2021
    # (£326.65); someone born 6 April 2003 turned 19 on 6 April 2022 and
    # was 19 throughout 2022-23 (£0); someone born 6 October 2006 turned 16 on
    # 6 October 2022 (£326.65).
    families = [
        [
            carer(
                2022,
                age=18,
                hours=16,
                date_of_birth=20031020,
                young_carer_grant_last_application=20210601,
            )
        ],
        [carer(2022, age=19, hours=16, date_of_birth=20030406)],
        [carer(2022, age=16, hours=16, date_of_birth=20061006)],
        [carer(2022, age=18, hours=16)],
        [carer(2022, age=19, hours=16)],
    ]
    np.testing.assert_allclose(
        simulate(families).calculate("young_carer_grant", 2022),
        [326.65, 0, 326.65, 326.65, 0],
        atol=0.01,
    )


def test_two_families_in_one_run_one_with_birthday_and_one_without():
    # In one simulation, the carer whose entered birthday puts them at or above the
    # upper age on the opening day gets £0 by law, while the carer of the same whole
    # age with no birthday entered keeps the year's grant (£300 in 2019-20; £390.25
    # in 2025-26).
    np.testing.assert_allclose(
        simulate(
            [
                [carer(2019, age=18, hours=16, date_of_birth=20001020)],
                [carer(2019, age=18, hours=16)],
            ]
        ).calculate("young_carer_grant", 2019),
        [0, 300],
        atol=0.01,
    )
    np.testing.assert_allclose(
        simulate(
            [
                [
                    carer(
                        2019, age=18, hours=16, months_since_last_birthday=11 + 17 / 31
                    )
                ],
                [carer(2019, age=18, hours=16)],
            ]
        ).calculate("young_carer_grant", 2019),
        [0, 300],
        atol=0.01,
    )
    np.testing.assert_allclose(
        simulate(
            [
                [carer(2025, age=19, hours=16, date_of_birth=20051115)],
                [carer(2025, age=19, hours=16)],
            ]
        ).calculate("young_carer_grant", 2025),
        [0, 390.25],
        atol=0.01,
    )
    np.testing.assert_allclose(
        simulate(
            [
                [
                    carer(
                        2025, age=19, hours=16, months_since_last_birthday=10 + 21 / 30
                    )
                ],
                [carer(2025, age=19, hours=16)],
            ]
        ).calculate("young_carer_grant", 2025),
        [0, 390.25],
        atol=0.01,
    )


@pytest.mark.parametrize(
    "year, age, too_old, young_enough",
    [(2019, 18, 20001021, 20001022), (2025, 19, 20051116, 20051117)],
)
def test_carers_in_one_home_when_one_has_reached_the_upper_age(
    year, age, too_old, young_enough
):
    # Regulations 7(4), 7(5) and 10: a home gets one grant, for the oldest carer who
    # can have it. Partners who care for different people get one each if no other
    # carer in the home can have it.
    def grants(couple, *others):
        people = {
            f"p{i}": {**carer(year, hours=16, **who)}
            for i, who in enumerate([*couple, *others])
        }
        names = list(people)
        units = {
            "couple": {
                "members": names[: len(couple)],
                "partners_care_for_same_severely_disabled_person": {year: False},
            },
            **{f"b{name}": {"members": [name]} for name in names[len(couple) :]},
        }
        simulation = Simulation(
            situation={
                "people": people,
                "benunits": units,
                "households": {
                    "home": {"members": names, "region": {year: "SCOTLAND"}}
                },
            }
        )
        paid = simulation.calculate("young_carer_grant", year)
        return list(np.round(paid / AMOUNT[year], 4))

    older = {"age": age, "date_of_birth": too_old}
    fits = {"age": age, "date_of_birth": young_enough}
    # The grant passes to a younger carer in another family.
    assert grants([older], {"age": 17}) == [0, 1]
    # Partners: one, both or neither has reached the age.
    assert grants([fits, older]) == [1, 0]
    assert grants([older, older]) == [0, 0]
    assert grants([fits, fits]) == [1, 1]
    # A third carer who is too old no longer keeps the second partner from a grant.
    assert grants([fits, fits], older) == [1, 1, 0]
    assert grants([fits, older], older) == [1, 0, 0]


@pytest.mark.parametrize(
    "born, first_year, paid_years",
    [
        (20101201, 2026, range(2026, 2030)),
        (20100406, 2025, range(2026, 2030)),
        (20100405, 2025, range(2025, 2029)),
        (20080229, 2023, range(2023, 2027)),
        (20051117, 2021, (2021, 2022, 2023, 2025)),
        (20051116, 2021, (2021, 2022, 2023)),
        (20031020, 2019, range(2019, 2022)),
        (20001022, 2019, (2019,)),
    ],
)
def test_no_more_grants_than_regulation_7_6_allows(born, first_year, paid_years):
    # A carer who applies as early as possible and again a year later: three
    # grants at 16, 17 and 18, and a fourth at 19 since 16 November 2025.
    years = range(first_year, first_year + 6)
    person = {
        "age": {y: y - born // 10000 - (born % 10000 > 1006) for y in years},
        "date_of_birth": {y: born for y in years},
        "care_hours": {y: 16 for y in years},
    }
    simulation = simulate([[person]])
    paid = [y for y in years if simulation.calculate("young_carer_grant", y)[0] > 0]
    assert paid == list(paid_years)
