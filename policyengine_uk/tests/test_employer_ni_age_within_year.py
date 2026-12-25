"""Employer Class 1 National Insurance when an age limit falls inside the year.

SSCBA 1992 ss. 6(1), 9A and 9B test the earner's age when earnings are paid:
nothing is due under 16, and earnings up to the upper secondary threshold are
zero-rated under 21 (from 2015-16), or for an apprentice under 25 (from
2016-17). The model spreads pay evenly over the month ends from April to March.

Worked case, 2025-26, pay of £30,000 (£2,500 a month). On a payday when no zero
rate applies the employer owes 15% x (2,500 - 5,000 / 12) = £312.50, and
£3,750 over twelve. Turning 21 on 6 October 2025 leaves six paydays (October to
March): £1,875. Turning 21 on 6 November leaves five: £1,562.50.

The property tests compare the model with a payday-by-payday calculation from
the date of birth, written with datetime and the statutory amounts below.
"""

import datetime

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

# Tax year: annual secondary threshold, secondary rate, annual upper secondary
# threshold for under-21s, and for apprentices (None before s.9B began).
LAW = {
    2015: (156 * 52, 0.138, 815 * 52, None),
    2016: (156 * 52, 0.138, 827 * 52, 827 * 52),
    2017: (157 * 52, 0.138, 866 * 52, 866 * 52),
    2018: (162 * 52, 0.138, 892 * 52, 892 * 52),
    2019: (166 * 52, 0.138, 962 * 52, 962 * 52),
    2020: (169 * 52, 0.138, 962 * 52, 962 * 52),
    2021: (170 * 52, 0.138, 50_270, 50_270),
    2023: (9_100, 0.138, 50_270, 50_270),
    2024: (9_100, 0.138, 50_270, 50_270),
    2025: (5_000, 0.15, 50_270, 50_270),
    2026: (5_000, 0.15, 50_270, 50_270),
}
COUNTRIES = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
RATE = "gov.hmrc.national_insurance.class_1.employer_scale[1].rate"
PROPERTY_SETTINGS = settings(
    max_examples=12,
    deadline=None,
    derandomize=True,
    suppress_health_check=list(HealthCheck),
)


def age_on(birth, day):
    # A 29 February birthday falls on the 28th in other years, as everywhere in
    # the model (policyengine_uk.utils.dates.add_months_to_yyyymmdd).
    if (birth.month, birth.day) == (2, 29):
        birth = birth.replace(day=28)
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))


def paydays(year):
    firsts = [datetime.date(year, month, 1) for month in range(5, 13)]
    firsts += [datetime.date(year + 1, month, 1) for month in range(1, 5)]
    return [first - datetime.timedelta(days=1) for first in firsts]


def statutory(year, birth, pay, apprentice):
    threshold, rate, under_21, apprentices = LAW[year]
    total = 0
    for payday in paydays(year):
        age = age_on(birth, payday)
        if age < 16:
            continue
        start = threshold
        if age < 21:
            start = max(start, under_21)
        if apprentice and age < 25 and apprentices:
            start = max(start, apprentices)
        total += rate * max(pay - start, 0) / 12
    return total


def simulate(year, people, reform=None):
    """people: (date of birth, pay, apprentice), each in their own household."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, (birth, pay, apprentice) in enumerate(people):
        situation["people"][f"p{i}"] = {
            "age": {year: age_on(birth, datetime.date(year, 10, 6))},
            "date_of_birth": {year: int(birth.strftime("%Y%m%d"))},
            "employment_income": {year: pay},
            "is_apprentice": {year: apprentice},
        }
        situation["benunits"][f"b{i}"] = {"members": [f"p{i}"]}
        situation["households"][f"h{i}"] = {
            "members": [f"p{i}"],
            "country": {year: COUNTRIES[i % 4]},
        }
    return Simulation(situation=situation, reform=reform)


def values(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


D = datetime.date
CASES = [
    # date of birth, apprentice, pay, employer NI in 2025-26
    (D(2004, 10, 6), False, 30_000, 1_875.00),  # 6 paydays at 21
    (D(2004, 11, 6), False, 30_000, 1_562.50),  # 5 paydays at 21
    (D(2000, 10, 6), True, 30_000, 1_875.00),  # apprentice turning 25
    (D(2000, 11, 6), True, 30_000, 1_562.50),
    (D(2004, 4, 6), False, 30_000, 3_750.00),  # 21 all year
    (D(2005, 4, 6), False, 30_000, 0),  # 20 all year
    (D(2004, 10, 31), False, 30_000, 1_875.00),  # 21 on the October payday
    (D(2004, 11, 1), False, 30_000, 1_562.50),  # a day after it
    (D(2005, 3, 31), False, 30_000, 312.50),  # 21 on the last payday
    (D(2005, 4, 1), False, 30_000, 0),  # after the last payday
    # Turning 16: 15% x (60,270 - 50,270) / 12 = 125 a payday from then on.
    (D(2009, 10, 6), False, 60_270, 750.00),
    (D(2009, 11, 6), False, 60_270, 625.00),
    # An apprentice who turns 21 keeps the apprentice zero rate.
    (D(2004, 10, 6), True, 30_000, 0),
    # Pay at and around the secondary threshold, and none.
    (D(2004, 10, 6), False, 5_000, 0),
    (D(2004, 10, 6), False, 5_012, 0.90),  # 6 x 15% x 1
    (D(2004, 10, 6), False, 0, 0),
    (D(2004, 10, 6), False, -500, 0),
]


def test_employer_ni_follows_each_payday():
    simulation = simulate(2025, [(birth, pay, app) for birth, app, pay, _ in CASES])
    result = values(simulation, "ni_class_1_employer", 2025)
    np.testing.assert_allclose(result, [case[-1] for case in CASES], atol=0.01)


def test_levy_repeal_during_apprentice_birthday_year():
    # Seven apprentice payments before repeal, four after, then March at 25.
    cases = [(D(1980, 3, 27), 95_376, False), (D(1998, 3, 27), 95_376, True)]
    expected = (
        (7 * 0.1505 + 4 * 0.138) * (95_376 - 50_270) + 0.138 * (95_376 - 9_100)
    ) / 12
    simulation = simulate(2022, cases)
    charge = values(simulation, "ni_class_1_employer", 2022)
    # A full-year adult still uses April's rate (#1807).
    assert charge[0] == np.float32(0.1505) * np.float32(95_376 - 9_100)
    assert charge[1] == pytest.approx(expected, abs=0.01)


def test_levy_repeal_in_employer_costs():
    cases = [(D(1998, 3, 27), 95_376, True)]
    simulation = simulate(2022, cases, reform={RATE: {"2022": 0.16}})
    # £7,026.98 using annual limits, as worked above.
    for variable in (
        "baseline_employer_cost",
        "adjusted_employer_cost",
        "employer_cost",
    ):
        assert values(simulation, variable, 2022)[0] == pytest.approx(
            102_402.98, abs=0.02
        )


def test_child_below_annual_upper_limit():
    # SI 2001/1004 reg 11(3B), £3,532 monthly and £42,385 annually.
    cases = [(D(1999, 10, 16), pay, False) for pay in (42_384, 42_385)]
    simulation = simulate(2015, cases)
    np.testing.assert_array_equal(
        values(simulation, "ni_class_1_employer", 2015), [0, 0]
    )


def test_couple_members_keep_their_own_birthdays():
    situation = {
        "people": {
            "younger": {
                "age": {2025: 20},
                "date_of_birth": {2025: 20041106},
                "employment_income": {2025: 30_000},
            },
            "older": {
                "age": {2025: 40},
                "employment_income": {2025: 30_000},
            },
        },
        "benunits": {"b": {"members": ["younger", "older"]}},
        "households": {"h": {"members": ["younger", "older"]}},
    }
    result = values(Simulation(situation=situation), "ni_class_1_employer", 2025)
    np.testing.assert_allclose(result, [1_562.50, 3_750], atol=0.01)


people = st.lists(
    st.tuples(
        st.integers(14, 26),
        st.integers(0, 365),
        st.one_of(st.integers(0, 90_000), st.sampled_from([5_000, 9_100, 50_270])),
        st.booleans(),
    ),
    min_size=8,
    max_size=24,
)


@PROPERTY_SETTINGS
@given(st.sampled_from(sorted(LAW)), people)
def test_employer_ni_matches_payday_calculation(year, drawn):
    cases = [
        (D(year - age, 10, 6) - datetime.timedelta(days=days), pay, apprentice)
        for age, days, pay, apprentice in drawn
    ]
    result = values(simulate(year, cases), "ni_class_1_employer", year)
    expected = [statutory(year, *case) for case in cases]
    np.testing.assert_allclose(result, expected, atol=0.03)


def test_salary_sacrifice_excess_follows_each_payday():
    # 2029-30: a £5,000 sacrifice is £3,000 over the £2,000 cap. Turning 21 on
    # 6 October 2029 leaves six paydays: 15% x 3,000 / 2 = £225.
    simulation = simulate(2029, [(D(2008, 10, 6), 30_000, False)])
    simulation.set_input(
        "pension_contributions_via_salary_sacrifice", 2029, np.array([5_000.0])
    )
    result = values(simulation, "salary_sacrifice_pension_ni_employer", 2029)
    assert result[0] == pytest.approx(225, abs=0.01)


def test_rate_rise_holds_employer_cost_across_a_birthday():
    # The rate rises from 15% to 16%. Turning 21 on 6 October 2025, half the
    # year is charged above £5,000 and half above the upper secondary
    # threshold. At £30,000, cost is 30,000 + 1,875 = £31,875, and pay P
    # solves P + 0.08 x (P - 5,000) = 31,875, so P = 32,275 / 1.08 = £29,884.26.
    # At £80,000 both halves are charged, so both sides of the equation bend.
    birth = D(2004, 10, 6)
    simulation = simulate(
        2025,
        [(birth, pay, False) for pay in (30_000, 5_000, 50_300, 80_000)],
        reform={RATE: {"2025": 0.16}},
    )
    baseline = values(simulation, "baseline_employer_cost", 2025)
    adjusted = values(simulation, "adjusted_employer_cost", 2025)
    cost = values(simulation, "employer_cost", 2025)
    pay = values(simulation, "employment_income", 2025)
    upper = 966.73 * 52
    assert baseline[0] == pytest.approx(31_875, abs=0.01)
    assert pay[0] == pytest.approx(32_275 / 1.08, abs=0.01)
    assert baseline[3] == pytest.approx(
        80_000 + 0.075 * 75_000 + 0.075 * (80_000 - upper), abs=0.02
    )
    np.testing.assert_allclose(adjusted, baseline, atol=0.02)
    np.testing.assert_allclose(cost, baseline, atol=0.02)


def test_no_pay_change_for_a_child_with_no_employer_ni():
    # Under 16 all year, no contributions are due before or after the rise.
    simulation = simulate(
        2025, [(D(2010, 5, 1), 60_000, False)], reform={RATE: {"2025": 0.16}}
    )
    change = values(simulation, "employer_ni_fixed_employer_cost_change", 2025)
    assert change[0] == 0


def test_a_29_february_birthday_falls_on_the_28_february_payday():
    # 2024-25: 13.8% x (30,000 - 9,100) / 12 = 240.35 for February and March.
    simulation = simulate(2024, [(D(2004, 2, 29), 30_000, False)])
    result = values(simulation, "ni_class_1_employer", 2024)
    assert result[0] == pytest.approx(480.70, abs=0.01)


def test_a_negative_rate_holds_employer_cost():
    # A 5% subsidy above £5,000. At 40, cost is 30,000 + 3,750 = £33,750, and
    # pay P solves P - 0.05 x (P - 5,000) = 33,750: 33,500 / 0.95 = £35,263.16.
    people = [(D(1985, 1, 1), 30_000, False), (D(2004, 10, 6), 80_000, False)]
    simulation = simulate(2025, people, reform={RATE: {"2025": -0.05}})
    pay = values(simulation, "employment_income", 2025)
    assert pay[0] == pytest.approx(33_500 / 0.95, abs=0.01)
    np.testing.assert_allclose(
        values(simulation, "adjusted_employer_cost", 2025),
        values(simulation, "baseline_employer_cost", 2025),
        atol=0.02,
    )


def test_an_upper_threshold_reform_moves_nobody_outside_its_band():
    simulation = simulate(
        2025,
        [(D(1985, 1, 1), 123_456, False)],
        reform={
            "gov.hmrc.national_insurance.class_1.thresholds.upper_secondary_threshold": {
                "2025": 500
            }
        },
    )
    change = values(simulation, "employer_ni_fixed_employer_cost_change", 2025)
    assert change[0] == 0
