"""Best Start Grant from its start in December 2018 (issue #3439).

SSI 2018/370: Schedule 2 (pregnancy and baby grant, from 10 December 2018),
Schedule 3 (early learning grant, applications from 29 April 2019, from the
child's 2nd birthday to six months after the 3rd) and Schedule 4 (school-age
grant, applications from 3 June 2019 for children born 1 March 2014 to 28
February 2015). SSI 2021/170, 2022/129 and 2023/111 uprated the amounts.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

# (first baby, later baby, early learning and school age)
AMOUNTS = {
    2019: (600, 300, 250),
    2020: (600, 300, 250),
    2021: (606, 303, 252.50),
    2022: (642.35, 321.20, 267.65),
    2023: (707.25, 353.65, 294.70),
    2024: (754.65, 377.35, 314.45),
    2025: (767.50, 383.75, 319.80),
    2026: (796.65, 398.35, 331.95),
}
ADULT = {"age": 30}


def simulate(year, families, region="SCOTLAND", reform=None, together=False):
    """``families`` is a list of (members, benefit unit inputs)."""
    people, benunits, households = {}, {}, {}
    for f, (members, inputs) in enumerate(families):
        names = [f"f{f}p{i}" for i in range(len(members))]
        for name, member in zip(names, members):
            people[name] = {key: {year: value} for key, value in member.items()}
        benunits[f"b{f}"] = {
            "members": names,
            **{key: {year: value} for key, value in inputs.items()},
        }
        households[f"h{f}"] = {"members": names, "region": {year: region}}
    if together:
        households = {"h": {"members": list(people), "region": {year: region}}}
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, reform=reform)


def grants(year, families, **options):
    return simulate(year, families, **options).calculate("best_start_grant", year)


ON_UC = {"universal_credit": 1_000}


@pytest.mark.parametrize("year", sorted(AMOUNTS))
def test_each_year(year):
    first, later, other = AMOUNTS[year]
    families = [
        ([ADULT, {"age": 0}], ON_UC),
        ([ADULT, {"age": 0}, {"age": 2}, {"age": 5}], ON_UC),
        ([ADULT, ADULT, {"age": 2}], ON_UC),
        ([ADULT, {"age": 5}], ON_UC),
        ([ADULT, {"age": 1}, {"age": 4}, {"age": 6}], ON_UC),
        ([ADULT, {"age": 0}], {"universal_credit": 0}),
    ]
    expected = [first, later + 2 * other, other, other, 0, 0]
    np.testing.assert_allclose(grants(year, families), expected, atol=0.01)


@pytest.mark.parametrize("year", [2015, 2016, 2017])
def test_nothing_before_the_grant(year):
    families = [([ADULT, {"age": 0}, {"age": 2}, {"age": 5}], ON_UC)]
    np.testing.assert_allclose(grants(year, families), [0])


def test_births_in_2018_19():
    # Ages are at 6 October 2018, so a birth after that day has a negative age.
    def born(date, age=-1):
        return {"age": age, "date_of_birth": date}

    families = [
        # Applications opened on 10 December 2018, for up to six months after birth.
        ([ADULT, born(20180609, 0)], ON_UC),
        ([ADULT, born(20180610, 0)], ON_UC),
        ([ADULT, born(20181209)], ON_UC),
        ([{**ADULT, "ssmg_reported": 500}, born(20181209)], ON_UC),
        ([ADULT, born(20181210)], ON_UC),
        ([ADULT, born(20190405)], ON_UC),
        ([ADULT, born(20190110), {"age": 3}], ON_UC),
        ([ADULT, born(20180601, 0)], ON_UC),
        # Still pregnant when the year ends, so she could apply from December.
        ([{**ADULT, "best_start_pregnancy_weeks": 24}], ON_UC),
        # The pregnancy that ended in the June birth brings no grant.
        ([{**ADULT, "best_start_pregnancy_weeks": 24}, born(20180601, 0)], ON_UC),
        # The other two payments had not begun.
        ([ADULT, {"age": 2}, {"age": 5}], ON_UC),
    ]
    expected = [0, 600, 600, 0, 600, 600, 300, 0, 600, 0, 0]
    np.testing.assert_allclose(grants(2018, families), expected, atol=0.01)


def test_an_older_child_is_under_16_when_the_family_could_first_apply():
    # Schedule 2 paragraph 6(2) looks at the day of the application, which could
    # not be before 10 December 2018. A child born on 10 December 2002 turned 16
    # that day.
    def family(baby, sibling, sibling_age):
        return (
            [
                ADULT,
                {"age": 0, "date_of_birth": baby},
                {"age": sibling_age, "date_of_birth": sibling},
            ],
            ON_UC,
        )

    families = [
        family(20180610, 20020801, 16),
        family(20180831, 20021210, 15),
        family(20180831, 20021211, 15),
    ]
    np.testing.assert_allclose(grants(2018, families), [600, 600, 300], atol=0.01)


def test_early_learning_in_its_first_year_covers_two_to_three_and_a_half():
    # Applications opened on 29 April 2019. A child born on 28 October 2015 was
    # already over three and a half; one born on 29 October 2015 was not,
    # until the end of that day.
    births = {
        (3, 20151028): 0,
        (3, 20151029): 250,
        (3, 20151030): 250,
        (2, 20170101): 250,
        (2, 20170405): 250,
        (2, 20170601): 250,
        (1, 20180405): 250,  # turns 2 on 5 April 2020, in 2019-20
        (1, 20180406): 0,  # turns 2 on 6 April 2020, in 2020-21
    }
    families = [
        ([ADULT, {"age": age, "date_of_birth": date}], ON_UC) for age, date in births
    ]
    np.testing.assert_allclose(grants(2019, families), list(births.values()), atol=0.01)


def test_early_learning_is_paid_once():
    # A child who was two when the payment began is paid in 2019-20 only.
    child = {"age": 3, "date_of_birth": 20170601}
    np.testing.assert_allclose(grants(2020, [([ADULT, child], ON_UC)]), [0])


def test_school_age_cohort_in_2019_20():
    families = [
        ([ADULT, {"age": age, "date_of_birth": date}], ON_UC)
        for age, date in [
            (5, 20140228),
            (5, 20140301),
            (4, 20150228),
            (4, 20150301),
        ]
    ]
    np.testing.assert_allclose(grants(2019, families), [0, 250, 250, 0], atol=0.01)


def test_a_second_family_does_not_share_the_grant():
    families = [
        ([ADULT, {"age": 0}], {"universal_credit": 0}),
        ([ADULT, {"age": 2}], ON_UC),
    ]
    result = grants(2021, families, together=True)
    np.testing.assert_allclose(result, [0, 252.50], atol=0.01)


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND"])
def test_only_in_scotland(region):
    families = [([ADULT, {"age": 0}, {"age": 2}], ON_UC)]
    np.testing.assert_allclose(grants(2021, families, region=region), [0])


def test_reported_maternity_grant_is_not_counted_twice():
    def reported(year, region, age=0):
        mother = {**ADULT, "ssmg_reported": 500}
        simulation = simulate(year, [([mother, {"age": age}], ON_UC)], region=region)
        return float(simulation.calculate("ssmg", year)[0])

    # SI 2018/1138 art 4 preserves the £500 grant claimed before 10 December
    # 2018 even for the January birth. The claim date determines the saving.
    assert reported(2017, "SCOTLAND") == 500
    assert reported(2018, "SCOTLAND") == 500
    assert reported(2018, "SCOTLAND", age=-0.25) == pytest.approx(500, abs=0.01)
    assert reported(2019, "SCOTLAND") == 0
    assert reported(2023, "SCOTLAND") == 0
    for region in ("LONDON", "WALES", "NORTHERN_IRELAND"):
        assert reported(2019, region) == 500


def test_a_reform_of_an_early_year():
    path = "gov.social_security_scotland.best_start_grant.early_learning_amount"
    families = [([ADULT, {"age": 2}], ON_UC)]
    result = grants(2020, families, reform={path: {"2020": 400}})
    np.testing.assert_allclose(result, [400], atol=0.01)


@pytest.mark.parametrize("year", [2019, 2020, 2021, 2022, 2023])
def test_drawn_families(year):
    rng = np.random.default_rng(year)
    first, later, other = AMOUNTS[year]
    families, expected = [], []
    for _ in range(80):
        adults = rng.integers(20, 50, rng.integers(1, 3)).tolist()
        children = rng.integers(0, 16, rng.integers(0, 5)).tolist()
        award = float(rng.choice([0, 0.01, 5_000]))
        members = [{"age": age} for age in [*adults, *children]]
        families.append((members, {"universal_credit": award}))
        babies = children.count(0)
        older = any(age > 0 for age in children)
        # The first baby takes the higher amount if there is no older child.
        total = babies * later + (first - later) * (babies > 0 and not older)
        total += other * (children.count(2) + children.count(5))
        if year == 2019:
            # Just over three when applications opened (born April 2016).
            total += other * children.count(3)
        expected.append(total * (award > 0))
    np.testing.assert_allclose(grants(year, families), expected, atol=0.02)
