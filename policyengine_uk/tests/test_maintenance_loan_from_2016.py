"""England's full-time maintenance loan for the academic years from 2016/17.

Education (Student Support) Regulations 2011 regs 80A to 80C and 105, for
courses begun since August 2016, as in force on 1 August of each year. The loan
is a maximum less £1 for every complete step of household income over £25,000,
with a faster step up to £42,875 for students who would have had the special
support grant (reg. 80B), and a smallest amount in pounds.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.scenario import Scenario

PLACES = ("LIVING_WITH_PARENTS", "AWAY_IN_LONDON", "AWAY_OUTSIDE_LONDON")

# For each year, in the order of PLACES: reg. 80A's maximum and step (which is
# also reg. 80B's step over £42,875), reg. 80B's maximum and first step, reg.
# 105's smallest loan; then reg. 80C's maximum and step from age 60.
LAW = {
    2016: (
        (6_904, 10_702, 8_200),
        (8.59, 8.34, 8.49),
        (8_144, 11_671, 9_347),
        (5.384, 5.743, 5.496),
        (3_039, 5_330, 3_821),
        (3_469, 5.46),
    ),
    2017: (
        (7_097, 11_002, 8_430),
        (8.36, 8.12, 8.26),
        (8_372, 11_998, 9_609),
        (5.237, 5.59, 5.346),
        (3_124, 5_479, 3_928),
        (3_566, 5.31),
    ),
    2018: (
        (7_324, 11_354, 8_700),
        (8.1, 7.87, 8.01),
        (8_640, 12_382, 9_916),
        (5.075, 5.418, 5.185),
        (3_224, 5_654, 4_054),
        (3_680, 5.15),
    ),
    2019: (
        (7_529, 11_672, 8_944),
        (7.88, 7.66, 7.79),
        (8_882, 12_729, 10_194),
        (4.936, 5.272, 5.043),
        (3_314, 5_812, 4_168),
        (3_783, 5.01),
    ),
    2020: (
        (7_747, 12_010, 9_203),
        (7.66, 7.46, 7.58),
        (9_140, 13_098, 10_490),
        (4.797, 5.13, 4.903),
        (3_410, 5_981, 4_289),
        (3_893, 4.87),
    ),
    2021: (
        (7_987, 12_382, 9_488),
        (7.43, 7.24, 7.36),
        (9_423, 13_504, 10_815),
        (4.653, 4.979, 4.76),
        (3_516, 6_166, 4_422),
        (4_014, 4.73),
    ),
    2022: (
        (8_171, 12_667, 9_706),
        (7.27, 7.08, 7.2),
        (9_640, 13_815, 11_064),
        (4.551, 4.867, 4.654),
        (3_597, 6_308, 4_524),
        (4_106, 4.63),
    ),
    2023: (
        (8_400, 13_022, 9_978),
        (7.08, 6.89, 7.01),
        (9_910, 14_202, 11_374),
        (4.431, 4.736, 4.531),
        (3_698, 6_485, 4_651),
        (4_221, 4.51),
    ),
    2024: (
        (8_610, 13_348, 10_227),
        (6.91, 6.73, 6.84),
        (10_158, 14_557, 11_658),
        (4.323, 4.624, 4.42),
        (3_790, 6_647, 4_767),
        (4_327, 4.4),
    ),
    2025: (
        (8_877, 13_762, 10_544),
        (6.71, 6.53, 6.64),
        (10_473, 15_008, 12_019),
        (4.196, 4.487, 4.289),
        (3_907, 6_853, 4_915),
        (4_461, 4.27),
    ),
    2026: (
        (9_118, 14_135, 10_830),
        (6.54, 6.36, 6.47),
        (10_757, 15_415, 12_345),
        (4.088, 4.37, 4.179),
        (4_013, 7_039, 5_048),
        (4_582, 4.16),
    ),
}


def student(income, place="AWAY_OUTSIDE_LONDON", support=False, **inputs):
    return {
        "age": 20,
        "maintenance_loan_in_higher_education": True,
        "maintenance_loan_household_income": income,
        "maintenance_loan_living_arrangement": place,
        "maintenance_loan_entitled_to_benefits": support,
        **inputs,
    }


def loans(year, students, region="NORTH_WEST", variable="maintenance_loan", **options):
    """Each student in a home of their own, in one simulation."""
    people, benunits, households = {}, {}, {}
    for n, inputs in enumerate(students):
        people[f"student {n}"] = {k: {year: v} for k, v in inputs.items()}
        benunits[f"family {n}"] = {"members": [f"student {n}"]}
        households[f"home {n}"] = {
            "members": [f"student {n}"],
            "region": {year: region},
        }
    situation = {"people": people, "benunits": benunits, "households": households}
    simulation = Simulation(situation=situation, **options)
    return np.asarray(simulation.calculate(variable, year), dtype=float).tolist()


def test_the_first_year_of_the_scheme():
    """2016/17, £30,000 of household income: 588 complete steps of £8.49 away
    from home, 599 of £8.34 in London, 582 of £8.59 at home."""
    students = [student(30_000, place) for place in PLACES]
    assert loans(2016, students) == [6_904 - 582, 10_702 - 599, 8_200 - 588]


def test_special_support_in_the_first_and_last_of_the_years_added():
    """£45,000 away from home. 2016/17: 3,252 steps of £5.496 up to £42,875 and
    250 of £8.49 above it. 2024/25: 4,044 of £4.42 and 310 of £6.84."""
    students = [student(45_000, support=True)]
    assert loans(2016, students) == [9_347 - 3_252 - 250]
    assert loans(2024, students) == [11_658 - 4_044 - 310]


def test_from_age_60_in_the_first_year():
    """3,469 less 915 complete steps of £5.46."""
    assert loans(2016, [student(30_000, age=60)]) == [2_554]


def steps(pence_over, step):
    """Complete steps, in whole tenths of a penny."""
    return max(pence_over, 0) * 10 // round(step * 1_000)


@pytest.mark.parametrize("year", LAW)
def test_every_rate_of_every_year(year):
    """Either side of each threshold and step, below nil, and far above, in
    whole pence worked out without the model."""
    maximum, taper, special_maximum, first_taper, smallest, over_60 = LAW[year]
    students, expected = [], []
    for place, high, step, special_high, first_step, low in zip(
        PLACES, maximum, taper, special_maximum, first_taper, smallest
    ):
        # The tenth step above £25,000, and a penny less.
        tenth = 2_500_000 + round(step * 1_000)
        incomes = [-500_000, 0, 2_500_000, 2_500_001, tenth, tenth - 1, 3_456_789]
        incomes += [4_287_500, 4_287_501, 4_999_999, 6_000_000, 20_000_000]
        for pence in incomes:
            over = pence - 2_500_000
            students.append(student(pence / 100, place))
            expected.append(max(high - steps(over, step), low))
            students.append(student(pence / 100, place, support=True))
            cut = steps(min(over, 1_787_500), first_step) + steps(
                over - 1_787_500, step
            )
            expected.append(max(special_high - cut, low))
            students.append(student(pence / 100, place, age=60))
            left = over_60[0] - steps(over, over_60[1])
            expected.append(left if left >= 50 else 0)
    assert loans(year, students) == expected


def test_only_england_and_only_students():
    year = 2019
    # 5,000 / 7.79 is 641 complete steps.
    assert loans(year, [student(30_000)]) == [8_944 - 641]
    for region in ("SCOTLAND", "WALES", "NORTHERN_IRELAND"):
        assert loans(year, [student(30_000)], region) == [0]
    nobody = [
        student(30_000, maintenance_loan_in_higher_education=False),
        student(30_000, age=17),
    ]
    assert loans(year, nobody) == [0, 0]


def test_two_families_and_a_couple_of_students():
    """2020/21, one home in London: two student partners with £28,000 between
    them, and a lodger who studies, on £12,000. £1,130 comes off for a partner
    with an award (Sch. 4 paras 6(1) and 5(2)(c)), which leaves £26,870: 250
    complete steps of £7.46."""
    year = 2020
    people = {
        "first": {"age": 24, "adjusted_net_income": 20_000},
        "second": {"age": 23, "adjusted_net_income": 8_000},
        "lodger": {"age": 26, "adjusted_net_income": 12_000},
    }
    situation = {
        "people": {
            name: {
                "maintenance_loan_in_higher_education": {year: True},
                **{key: {year: value} for key, value in inputs.items()},
            }
            for name, inputs in people.items()
        },
        "benunits": {
            "couple": {"members": ["first", "second"]},
            "lodger family": {"members": ["lodger"]},
        },
        "households": {"home": {"members": list(people), "region": {year: "LONDON"}}},
    }
    result = Simulation(situation=situation).calculate("maintenance_loan", year)
    assert result.tolist() == [12_010 - 250, 12_010 - 250, 12_010]


def test_a_reform_to_one_year():
    """A smallest loan of £6,000 in 2018/19 only."""
    path = "gov.dfe.maintenance_loans.full_time.minimum.away_outside_london"
    scenario = Scenario(parameter_changes={path: {"2018": 6_000}})
    rich = [student(150_000)]
    assert loans(2018, rich, scenario=scenario) == [6_000]
    assert loans(2019, rich, scenario=scenario) == [4_168]
