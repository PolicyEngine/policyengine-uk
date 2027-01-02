"""Income doesn't cut a care leaver's maintenance loan in England from 2026/27.

Education (Student Support) Regulations 2011 regs 80A(5), 80B(7) and 80C(4), for
academic years that begin on or after 1 August 2026 (SI 2026/130 reg. 2(2)(b)).
In every year a care leaver is an independent student, whose parents' income
doesn't count (Sch. 4 para. 2(1)(f)).
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.scenario import Scenario

PLACES = ("LIVING_WITH_PARENTS", "AWAY_IN_LONDON", "AWAY_OUTSIDE_LONDON")


def student(income, care_leaver=True, place="AWAY_OUTSIDE_LONDON", **inputs):
    return {
        "age": 20,
        "maintenance_loan_in_higher_education": True,
        "maintenance_loan_household_income": income,
        "maintenance_loan_living_arrangement": place,
        "maintenance_loan_entitled_to_benefits": False,
        "maintenance_loan_care_leaver": care_leaver,
        **inputs,
    }


def calculate(variable, year, families, region="NORTH_WEST", **options):
    """Each home holds families, and each family is a list of people's inputs."""
    people, benunits, households = {}, {}, {}
    for h, home in enumerate(families):
        members = []
        for b, family in enumerate(home):
            names = [f"person {h} {b} {n}" for n in range(len(family))]
            for name, inputs in zip(names, family):
                people[name] = {key: {year: value} for key, value in inputs.items()}
            benunits[f"family {h} {b}"] = {"members": names}
            members += names
        households[f"home {h}"] = {"members": members, "region": {year: region}}
    situation = {"people": people, "benunits": benunits, "households": households}
    result = Simulation(situation=situation, **options).calculate(variable, year)
    return np.asarray(result, dtype=float).tolist()


def loans(year, students, **options):
    """Each student in a home of their own, in one simulation."""
    return calculate("maintenance_loan", year, [[[s]] for s in students], **options)


def test_the_maximum_whatever_the_income():
    """2026/27, £80,000 away from home: 8,500 complete steps of £6.47 leave
    another student the smallest loan of £5,048."""
    students = [student(80_000), student(80_000, care_leaver=False)]
    assert loans(2026, students) == [10_830, 5_048]


@pytest.mark.parametrize(
    "support, maximums",
    [(False, (9_118, 14_135, 10_830)), (True, (10_757, 15_415, 12_345))],
)
def test_each_place_and_schedule(support, maximums):
    students = [
        student(income, place=place, maintenance_loan_entitled_to_benefits=support)
        for income in (-5_000, 0, 25_000, 25_006.47, 42_875, 1_000_000)
        for place in PLACES
    ]
    assert loans(2026, students) == [*maximums] * 6


def test_at_60_and_over():
    """At £80,000 the loan of £4,582 less £1 for each £4.16 is nil."""
    students = [
        student(80_000, age=age, care_leaver=care_leaver)
        for age in (59, 60, 75)
        for care_leaver in (True, False)
    ]
    assert loans(2026, students) == [10_830, 5_048, 4_582, 0, 4_582, 0]


@pytest.mark.parametrize(
    "year, smallest", [(2016, 3_821), (2024, 4_767), (2025, 4_915)]
)
def test_income_counts_before_2026(year, smallest):
    students = [student(80_000), student(80_000, care_leaver=False)]
    assert loans(year, students) == [smallest, smallest]


def test_the_rule_goes_on_after_2026():
    [care_leaver, full, cut] = loans(
        2028, [student(80_000), student(0, False), student(80_000, False)]
    )
    assert care_leaver == full > cut


def home_with_an_older_adult(**inputs):
    """A student of 20 with £2,000 a year in the home of someone of 50 who has
    £60,000, as two families."""
    adult = {"age": 50, "adjusted_net_income": 60_000, "is_household_head": True}
    young = {
        "age": 20,
        "adjusted_net_income": 2_000,
        "is_household_head": False,
        "maintenance_loan_in_higher_education": True,
        "maintenance_loan_living_arrangement": "AWAY_OUTSIDE_LONDON",
        **inputs,
    }
    return [[adult], [young]]


@pytest.mark.parametrize(
    "year, maximum", [(2016, 8_200), (2025, 10_544), (2026, 10_830)]
)
def test_a_care_leaver_is_independent_in_every_year(year, maximum):
    """The older adult's £60,000 counts for another student, not a care leaver."""
    homes = [
        home_with_an_older_adult(maintenance_loan_care_leaver=True),
        home_with_an_older_adult(),
    ]
    income = calculate("maintenance_loan_household_income", year, homes)
    assert income[1::2] == [2_000, 62_000]
    loan = calculate("maintenance_loan", year, homes)
    assert loan[0::2] == [0, 0]
    assert loan[1] == maximum > loan[3]


def test_a_partners_income_counts_until_2026():
    """A care leaver whose partner has £40,000: 2,088 complete steps of £6.64
    in 2025/26, after £1,130 off for a partner with an award (Sch. 4 paras 6(1)
    and 5(2)(c)), and none in 2026/27. The partner studies too, without having
    been in care: 2,259 steps, and 2,318 of £6.47."""
    pair = [
        {
            "age": age,
            "adjusted_net_income": income,
            "maintenance_loan_in_higher_education": True,
            "maintenance_loan_care_leaver": care_leaver,
        }
        for age, income, care_leaver in ((22, 0, True), (24, 40_000, False))
    ]
    assert calculate("maintenance_loan", 2025, [[pair]]) == [
        10_544 - 2_088,
        10_544 - 2_259,
    ]
    assert calculate("maintenance_loan", 2026, [[pair]]) == [10_830, 10_830 - 2_318]


def test_a_care_leaver_must_still_qualify():
    nobody = [
        student(0, maintenance_loan_in_higher_education=False),
        student(0, age=17),
    ]
    assert loans(2026, nobody) == [0, 0]
    for region in ("SCOTLAND", "WALES", "NORTHERN_IRELAND"):
        assert loans(2026, [student(0)], region=region) == [0]


def test_a_reform_can_start_the_rule_earlier():
    path = "gov.dfe.maintenance_loans.care_leaver_income_ignored"
    scenario = Scenario(parameter_changes={path: {"2025": True}})
    students = [student(80_000), student(80_000, care_leaver=False)]
    assert loans(2025, students, scenario=scenario) == [10_544, 4_915]


def test_academic_year_commencement():
    students = [
        student(
            100_000,
            place="AWAY_IN_LONDON",
            maintenance_loan_entitled_to_benefits=True,
            maintenance_loan_academic_year_before_august=early,
        )
        for early in (True, False)
    ]
    # July uses reg 105(6C)(b) for 2025/26. August uses reg 80B(7).
    assert loans(2026, students) == [6_853, 15_415]
    assert loans(2027, students) == [15_415, 15_415]


def test_final_year_maxima():
    students = [
        student(
            31_608.04,
            place=place,
            maintenance_loan_entitled_to_benefits=support,
            maintenance_loan_final_year=True,
        )
        for support in (False, True)
        for place in PLACES
    ]
    students.append(
        student(31_608.04, False, PLACES[1], maintenance_loan_final_year=True)
    )
    # Regs 80A(3) and 80B(4). The last student still loses 1,039 steps.
    assert loans(2026, students) == [
        8_579,
        13_096,
        10_242,
        10_255,
        14_447,
        11_800,
        13_096 - 1_039,  # Reg 80A(3), £6,608.04 / £6.36.
    ]


def test_adult_grant_with_separate_sponsor():
    homes = []
    for sponsor, income in [(-50_000, 25_000), (60_000, 25_000), (60_000, 40_669)]:
        home = home_with_an_older_adult(
            maintenance_loan_care_leaver=True,
            adult_dependants_grant_has_other_adult_dependant=True,
            net_income=income,
        )
        home[0][0]["net_income"] = sponsor
        homes.append(home)
    # The last student's £873 excess contributes 100 complete £8.73 steps.
    assert calculate("adult_dependants_grant", 2026, homes)[1::2] == [
        3_545,
        3_545,
        3_445,
    ]


def test_adult_grant_partner_taper():
    homes = [
        [
            [
                dict(
                    age=26,
                    maintenance_loan_in_higher_education=True,
                    maintenance_loan_care_leaver=True,
                    net_income=0,
                ),
                dict(age=27, net_income=income),
            ]
        ]
        for income in (8_746, 9_746, 16_000)
    ]
    assert calculate("adult_dependants_grant", 2026, homes)[::2] == [3_545, 3_045, 0]


def test_negative_sponsor_loss():
    homes = []
    for care in (False, True):
        home = home_with_an_older_adult(
            maintenance_loan_care_leaver=care,
            net_income=80_000,
            travel_grant_abroad_placement=True,
            travel_grant_eligible_expenses=2_600,
        )
        home[0][0]["net_income"] = -60_000
        homes.append(home)
    assert calculate("maintenance_loan_household_income", 2025, homes)[1::2] == [
        20_000,
        80_000,
    ]
    assert calculate("maintenance_loan", 2025, homes)[1::2] == [10_544, 4_915]
    assert calculate("travel_grant", 2025, homes)[1::2] == [2_297, 0]


@pytest.mark.parametrize("care_leaver, income", [(True, 0), (False, 60_000)])
def test_a_care_leaver_in_the_parents_family(care_leaver, income):
    """Independent in every year, so the parents' income doesn't count."""
    young = {
        "age": 20,
        "employment_income": 8_000,
        "maintenance_loan_in_higher_education": True,
        "maintenance_loan_care_leaver": care_leaver,
    }
    home = [[{"age": 50, "employment_income": 60_000}, young]]
    result = calculate("maintenance_loan_household_income", 2024, [home])
    assert result[1] == income


def test_final_year_before_exemption():
    homes = [
        [
            [{"age": 50, "employment_income": 23_000}],
            [
                {
                    "age": 19,
                    "employment_income": 12_000,
                    "maintenance_loan_in_higher_education": True,
                    "maintenance_loan_care_leaver": True,
                    "maintenance_loan_living_arrangement": "AWAY_IN_LONDON",
                    "maintenance_loan_final_year": True,
                }
            ],
        ]
    ]
    assert calculate("maintenance_loan", 2025, homes)[1] == 12_750


@pytest.mark.parametrize(
    "year, early, maximum, smallest",
    [
        (2016, False, 9_914, 4_855),
        (2019, False, 10_813, 5_295),
        (2026, False, 13_096, 6_413),
        # A start from January to July 2026 has the rates of 2025/26.
        (2026, True, 12_750, 6_244),
    ],
)
def test_final_year_of_other_students(year, early, maximum, smallest):
    """Regs 80A(3) and 105(6B), ordinary schedule, away in London."""
    students = [
        student(
            income,
            False,
            "AWAY_IN_LONDON",
            maintenance_loan_final_year=True,
            maintenance_loan_academic_year_before_august=early,
        )
        for income in (0, 25_000, 100_000)
    ]
    assert loans(year, students) == [maximum, maximum, smallest]


def test_final_special_support_steps():
    # Reg 80B(4), ten complete London steps of £4.295 at £25,042.95.
    students = [
        student(
            amount,
            False,
            "AWAY_IN_LONDON",
            maintenance_loan_final_year=True,
            maintenance_loan_entitled_to_benefits=True,
        )
        for amount in (25_042.94, 25_042.95, 25_042.96, 100_000)
    ]
    # Reg 105(6D)(b) sets the London final-year minimum.
    assert loans(2026, students) == [14_438, 14_437, 14_437, 6_413]
