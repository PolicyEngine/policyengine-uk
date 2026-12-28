"""Attendance Allowance's age test and the benefits that rule it out (#3410).

SSCBA 1992 s. 64(1): the person has attained pensionable age (65 or over until
6 December 2018) and is not entitled to an allowance within s. 64(1A):
personal independence payment, Adult Disability Payment or the care component
of disability living allowance. Northern Ireland's s. 64 named only the care
component until 2 May 2016.
"""

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

# SSCBA 1992 Schedule 4 Part III para 1, typed in from each April's text.
RATES = {
    2015: (82.30, 55.10),
    2016: (82.30, 55.10),
    2017: (83.10, 55.65),
    2018: (85.60, 57.30),
    2019: (87.65, 58.70),
    2020: (89.15, 59.70),
    2021: (89.60, 60.00),
    2022: (92.40, 61.85),
    2023: (101.75, 68.10),
    2024: (108.55, 72.65),
    2025: (110.40, 73.90),
    2026: (114.60, 76.70),
}
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def simulate(people, year, reform=None, regions=None, together=False):
    names = [f"p{i}" for i in range(len(people))]
    regions = regions or ["LONDON"] * len(people)
    groups = [names] if together else [[name] for name in names]
    return Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in person.items()}
                for name, person in zip(names, people)
            },
            "benunits": {f"b{name}": {"members": [name]} for name in names},
            "households": {
                f"h{i}": {"members": group, "region": {year: regions[i]}}
                for i, group in enumerate(groups)
            },
        },
        reform=reform,
    )


def higher(age, **facts):
    return {"age": age, "aa_category": "HIGHER", **facts}


@pytest.mark.parametrize("year", sorted(RATES))
def test_only_people_over_pension_age_are_paid_in_every_year_and_nation(year):
    high, low = RATES[year]
    cases = [
        (higher(30), 0),
        (higher(64), 0),
        (higher(68), high),
        ({"age": 90, "aa_category": "LOWER"}, low),
        ({"age": 90}, 0),
    ]
    people = [person for person, _ in cases for _ in REGIONS]
    regions = REGIONS * len(cases)
    result = simulate(people, year, regions=regions).calculate(
        "attendance_allowance", year
    )
    expected = [rate * 52 for _, rate in cases for _ in REGIONS]
    assert list(result) == pytest.approx(expected, abs=0.02)


def test_the_age_is_65_in_2018_19_and_pensionable_age_from_2019_20():
    # A woman of 64 is over State Pension age in 2015-16 (then about 62), but
    # the allowance still started at 65.
    woman = higher(64, gender="FEMALE")
    before = simulate([woman, higher(65)], 2015)
    assert before.calculate("is_SP_age", 2015)[0]
    assert list(before.calculate("attendance_allowance", 2015) > 0) == [False, True]
    assert simulate([higher(65)], 2018).calculate("attendance_allowance", 2018)[0] > 0
    # Pensionable age is 66 by October 2020.
    after = simulate([higher(65), higher(66)], 2021)
    assert list(after.calculate("attendance_allowance", 2021) > 0) == [False, True]


@pytest.mark.parametrize("year", sorted(RATES))
def test_pip_and_dla_care_rule_it_out_and_dla_mobility_does_not(year):
    """In Great Britain."""
    people = [
        higher(75, dla_sc_category="HIGHER"),
        higher(75, dla_sc_category="LOWER"),
        higher(75, dla_m_category="HIGHER"),
        higher(75, pip_dl_category="ENHANCED"),
        higher(75, pip_m_category="STANDARD"),
        higher(75, armed_forces_independence_payment=100),
    ]
    simulation = simulate(people, year)
    paid = simulation.calculate("attendance_allowance", year) > 0
    assert list(paid) == [False, False, True, False, False, True]
    flag = simulation.calculate("receives_higher_rate_attendance_allowance", year)
    assert list(flag) == list(paid)


def test_northern_ireland_named_personal_independence_payment_later():
    """£82.30 a week in 2015-16 and 2016-17, and £83.10 in 2017-18. The Act for
    Northern Ireland added personal independence payment on 2 May 2016, after
    the model reads 2016-17. The care component always ruled it out there."""
    people = [higher(75, pip_dl_category="ENHANCED")] * 2
    people += [higher(75, dla_sc_category="LOWER")] * 2
    regions = ["NORTHERN_IRELAND", "LONDON"] * 2
    for year, paid in ((2015, 82.30), (2016, 82.30), (2017, 0), (2026, 0)):
        result = simulate(people, year, regions=regions).calculate(
            "attendance_allowance", year
        )
        assert list(result) == pytest.approx([paid * 52, 0, 0, 0], abs=0.02)


def test_adult_disability_payment_joins_each_nations_list_on_its_own_date():
    """Adult Disability Payment entered for someone in Northern Ireland counts
    from 2025-26, and in Great Britain in 2024-25 too."""
    people = [higher(75, adult_disability_payment=1_000)] * 2
    regions = ["NORTHERN_IRELAND", "WALES"]
    for year, paid in ((2024, 108.55 * 52), (2025, 0)):
        result = simulate(people, year, regions=regions).calculate(
            "attendance_allowance", year
        )
        assert list(result) == pytest.approx([paid, 0], abs=0.02)


def test_adult_disability_payment_rules_it_out_in_scotland():
    person = higher(70, pip_m_category="STANDARD", has_transferred_to_adp=True)
    simulation = simulate([person], 2024, regions=["SCOTLAND"])
    assert simulation.calculate("adult_disability_payment", 2024)[0] > 0
    assert simulation.calculate("attendance_allowance", 2024)[0] == 0


def test_household_in_the_issue():
    people = [
        higher(75, state_pension_reported=9_000),
        higher(75, state_pension_reported=9_000, dla_sc_category="HIGHER"),
    ]
    income = simulate(people, 2026).calculate("household_net_income", 2026)
    # DLA highest care and Attendance Allowance higher rate are both £114.60.
    assert income[0] == pytest.approx(income[1], abs=0.02)


def test_another_persons_award_or_age_does_not_count():
    people = [higher(75), {"age": 40, "pip_dl_category": "ENHANCED"}, higher(40)]
    result = simulate(people, 2026, together=True).calculate(
        "attendance_allowance", 2026
    )
    assert list(result) == pytest.approx([114.60 * 52, 0, 0], abs=0.02)


@pytest.mark.parametrize("amount", [0, -10])
def test_a_nil_or_negative_award_rules_nothing_out(amount):
    result = simulate([higher(75, dla_sc=amount)], 2026).calculate(
        "attendance_allowance", 2026
    )
    assert list(result) == pytest.approx([114.60 * 52], abs=0.02)


def test_an_unpayable_award_does_not_make_someone_severely_disabled():
    result = simulate([higher(40), higher(70)], 2026).calculate(
        "is_severely_disabled_for_benefits", 2026
    )
    assert list(result) == [False, True]


def test_reforms_to_the_age_and_the_list():
    reform = {
        "gov.dwp.attendance_allowance.requires_pensionable_age": {"2026": False},
        "gov.dwp.attendance_allowance.minimum_age": {"2026": 50},
        "gov.dwp.attendance_allowance.excluding_benefits": {"2026": ["pip"]},
    }
    people = [higher(49), higher(50), higher(50, dla_sc_category="LOWER")]
    result = simulate(people, 2026, reform=reform).calculate(
        "attendance_allowance", 2026
    )
    assert list(result > 0) == [False, True, True]


@pytest.mark.parametrize(
    "region, paid", [("LONDON", False), ("NORTHERN_IRELAND", True)]
)
def test_a_reform_can_list_a_familys_benefit_in_one_nation(region, paid):
    simulation = Simulation(
        situation={
            "people": {
                "claimant": {"age": {2026: 75}, "aa_category": {2026: "HIGHER"}}
            },
            "benunits": {
                "family": {"members": ["claimant"], "child_benefit": {2026: 100}}
            },
            "households": {"home": {"members": ["claimant"], "region": {2026: region}}},
        },
        reform={
            "gov.dwp.attendance_allowance.excluding_benefits": {
                "2026": ["child_benefit"]
            }
        },
    )
    result = simulation.calculate("attendance_allowance", 2026)
    assert (result[0] > 0) == paid


@settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    year=st.sampled_from(sorted(RATES)),
    cases=st.lists(
        st.tuples(
            # Ages 63 to 67 are where pension age moved in these years; the
            # tests above cover them.
            st.one_of(st.integers(16, 62), st.integers(68, 95)),
            st.sampled_from(["NONE", "LOWER", "HIGHER"]),
            st.sampled_from(["NONE", "LOWER", "MIDDLE", "HIGHER"]),
            st.sampled_from(["NONE", "LOWER", "HIGHER"]),
            st.sampled_from(["NONE", "STANDARD", "ENHANCED"]),
            st.sampled_from(REGIONS),
        ),
        min_size=8,
        max_size=40,
    ),
)
def test_no_one_gets_two_awards_for_attendance(year, cases):
    people = [
        {
            "age": age,
            "aa_category": category,
            "dla_sc_category": care,
            "dla_m_category": mobility,
            "pip_dl_category": daily_living,
        }
        for age, category, care, mobility, daily_living, _ in cases
    ]
    simulation = simulate(people, year, regions=[case[-1] for case in cases])
    paid = simulation.calculate("attendance_allowance", year)
    for (age, category, care, _, daily_living, region), amount in zip(cases, paid):
        # PIP isn't on Northern Ireland's list until the model's 2017-18.
        pip_counts = region != "NORTHERN_IRELAND" or year >= 2017
        excluded = care != "NONE" or (daily_living != "NONE" and pip_counts)
        payable = age >= 68 and not excluded
        rate = {"NONE": 0, "HIGHER": RATES[year][0], "LOWER": RATES[year][1]}[category]
        assert amount == pytest.approx(rate * 52 * payable, abs=0.02)
