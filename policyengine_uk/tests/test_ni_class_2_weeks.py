"""Class 2 National Insurance in the year a person turns 16 or reaches State
Pension age.

SSCBA 1992 s.11(7) rules out contributions for any week "before that in which
the earner attains the age of 16, or after that in which the earner attains
pensionable age". Contribution weeks run from Sunday to Saturday, and the
year's first starts on the first Sunday after 5 April.

Worked case, 2021-22, £3.05 a week, profit of £30,000. The first week starts on
Sunday 11 April 2021. Reaching pensionable age on Wednesday 6 October 2021, in
the week of 3 October, leaves 26 weeks: £79.30. Reaching it on Saturday 6
November, the last day of the week of 31 October, leaves 30: £91.50.
"""

import datetime

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

# Tax year: weekly rate, a profit that makes the person liable.
RATES = {
    2015: 2.80,
    2016: 2.80,
    2017: 2.85,
    2018: 2.95,
    2019: 3.00,
    2020: 3.05,
    2021: 3.05,
    2022: 3.15,
    2023: 3.45,
    2024: 0,
    2025: 0,
}
COUNTRIES = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
D = datetime.date
DAY = datetime.timedelta(days=1)


def age_on(birth, day):
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))


def weeks_by_day(year, birth):
    """Contribution weeks with at least one day at 16 or over, and with at
    least one day not after the day the person turns 66 (their pensionable
    age, for births from 6 October 1954 to 5 April 1960)."""
    sunday = D(year, 4, 6)
    while sunday.weekday() != 6:
        sunday += DAY
    count = 0
    while sunday <= D(year + 1, 4, 5):
        saturday = sunday + 6 * DAY
        count += age_on(birth, saturday) >= 16 and age_on(birth, sunday - DAY) < 66
        sunday += 7 * DAY
    return count


def simulate(year, people, reform=None):
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, (birth, inputs) in enumerate(people):
        situation["people"][f"p{i}"] = {
            "age": {year: age_on(birth, D(year, 10, 6))},
            "date_of_birth": {year: int(birth.strftime("%Y%m%d"))},
            **{name: {year: value} for name, value in inputs.items()},
        }
        situation["benunits"][f"b{i}"] = {"members": [f"p{i}"]}
        situation["households"][f"h{i}"] = {
            "members": [f"p{i}"],
            "country": {year: COUNTRIES[i % 4]},
        }
    return Simulation(situation=situation, reform=reform)


def values(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


CASES = [
    # date of birth, profit, Class 2 in 2021-22
    (D(1955, 10, 6), 30_000, 79.30),  # 26 weeks
    (D(1955, 11, 6), 30_000, 91.50),  # Saturday: 30 weeks
    (D(1955, 11, 7), 30_000, 94.55),  # Sunday starts the 31st week
    (D(1955, 4, 6), 30_000, 0),  # before the first week starts
    (D(1955, 4, 10), 30_000, 0),  # Saturday 10 April, the day before it
    (D(1955, 4, 11), 30_000, 3.05),  # in the first week
    (D(1956, 4, 2), 30_000, 155.55),  # Saturday 2 April 2022: 51 weeks
    (D(1956, 4, 3), 30_000, 158.60),  # Sunday starts the 52nd and last week
    (D(1980, 1, 1), 30_000, 158.60),
    # Turning 16 on 6 October 2021: weeks 26 to 52 are 27 weeks.
    (D(2005, 10, 6), 30_000, 82.35),
    (D(2005, 11, 6), 30_000, 70.15),  # weeks 30 to 52: 23
    (D(2006, 4, 9), 30_000, 3.05),  # Saturday 9 April 2022 ends the 52nd week
    (D(2006, 4, 10), 30_000, 0),
    # The small profits threshold is still tested on the year's profit.
    (D(1955, 10, 6), 6_515, 79.30),
    (D(1955, 10, 6), 6_514, 0),
    (D(1955, 10, 6), 0, 0),
    (D(1955, 10, 6), -500, 0),
]


def test_class_2_counts_weeks_up_to_pension_age_and_from_16():
    simulation = simulate(
        2021, [(birth, {"self_employment_income": pay}) for birth, pay, _ in CASES]
    )
    result = values(simulation, "ni_class_2", 2021)
    np.testing.assert_allclose(result, [case[-1] for case in CASES], atol=0.01)


def test_couple_members_keep_their_own_weeks():
    situation = {
        "people": {
            "older": {
                "age": {2021: 66},
                "date_of_birth": {2021: 19551006},
                "self_employment_income": {2021: 30_000},
            },
            "younger": {"age": {2021: 40}, "self_employment_income": {2021: 30_000}},
        },
        "benunits": {"b": {"members": ["older", "younger"]}},
        "households": {"h": {"members": ["older", "younger"]}},
    }
    result = values(Simulation(situation=situation), "ni_class_2", 2021)
    np.testing.assert_allclose(result, [79.30, 158.60], atol=0.01)


@settings(
    max_examples=12,
    deadline=None,
    derandomize=True,
    suppress_health_check=list(HealthCheck),
)
@given(
    st.sampled_from(sorted(RATES)),
    st.lists(st.tuples(st.booleans(), st.integers(0, 730)), min_size=8, max_size=24),
)
def test_class_2_matches_a_calendar_count(year, drawn):
    births = []
    for old, days in drawn:
        old = old and 2021 <= year <= 2025
        birth = D(year - (66 if old else 16), 10, 6)
        birth += datetime.timedelta(days=days - 365)
        if old:
            birth = min(max(birth, D(1954, 10, 6)), D(1960, 4, 5))
        births.append(birth)
    simulation = simulate(
        year, [(birth, {"self_employment_income": 30_000}) for birth in births]
    )
    weeks = [weeks_by_day(year, birth) for birth in births]
    np.testing.assert_array_equal(values(simulation, "ni_class_2_weeks", year), weeks)
    np.testing.assert_allclose(
        values(simulation, "ni_class_2", year),
        [week * RATES[year] for week in weeks],
        atol=0.01,
    )


def test_a_reform_that_restores_class_2_counts_the_same_weeks():
    # 2025-26 has 53 weeks from Sunday 6 April 2025. Turning 66 on 6 October
    # 2025, in the week of 5 October, leaves 27 weeks at £3.50.
    simulation = simulate(
        2025,
        [(D(1959, 10, 6), {"self_employment_income": 30_000})],
        reform={"gov.hmrc.national_insurance.class_2.flat_rate": {"2025": 3.50}},
    )
    assert values(simulation, "ni_class_2", 2025)[0] == pytest.approx(94.50, abs=0.01)


def test_a_supplied_pension_age_status_holds_all_year():
    simulation = simulate(
        2021,
        [
            (D(1955, 10, 6), {"self_employment_income": 30_000, "is_SP_age": False}),
            (D(1980, 1, 1), {"self_employment_income": 30_000, "is_SP_age": True}),
        ],
    )
    result = values(simulation, "ni_class_2", 2021)
    np.testing.assert_allclose(result, [158.60, 0], atol=0.01)


def test_pension_credit_deducts_the_weeks_payable():
    # 2021-22, profit of £12,570, so no notional income tax. Class 4 is
    # 9% x (12,570 - 9,568) = £270.18, and Class 2 is 26 weeks, £79.30.
    simulation = simulate(2021, [(D(1955, 10, 6), {"self_employment_income": 12_570})])
    result = values(simulation, "pension_credit_self_employment_deductions", 2021)
    assert result[0] == pytest.approx(270.18 + 79.30, abs=0.01)


def test_esa_exempt_work_deducts_the_weeks_payable():
    # 2021-22, profit of £12,000, below the personal allowance. Class 4 is
    # 9% x (12,000 - 9,568) = £218.88. Class 2 is 30 weeks, £91.50, or 52.
    simulation = simulate(
        2021,
        [
            (D(1955, 11, 6), {"self_employment_income": 12_000}),
            (D(1980, 1, 1), {"self_employment_income": 12_000}),
        ],
    )
    result = values(simulation, "esa_exempt_work_earnings", 2021)
    expected = [(12_000 - 218.88 - 91.50) / 52, (12_000 - 218.88 - 158.60) / 52]
    np.testing.assert_allclose(result, expected, atol=0.01)


def test_a_man_reaching_65_in_2016():
    # Pensions Act 1995 Sch 4 para 1 rule (1): a man born on 6 November 1951
    # attains pensionable age at 65, on Sunday 6 November 2016. The first week
    # starts on 10 April, so that is the 31st: 31 x £2.80.
    simulation = simulate(
        2016, [(D(1951, 11, 6), {"self_employment_income": 30_000, "is_male": True})]
    )
    assert values(simulation, "ni_class_2", 2016)[0] == pytest.approx(86.80, abs=0.01)


def test_class_4_maximum_ignores_class_1_that_was_not_payable():
    # Reaches 66 on 20 April 2021, before the first month-end payday, so no
    # Class 1 is due on £50,000 of pay. Class 2 is two weeks, £6.10, which
    # brings in reg 100. Class 4 on £50,000 of profit is 9% x (50,000 - 9,568)
    # = £3,638.88. Step Four is 9% x 40,702 + 53 x 3.05 - 6.10 = £3,818.73,
    # more than 6.10 + 3,638.88, so Case 1 applies and the maximum doesn't bind.
    inputs = {"employment_income": 50_000, "self_employment_income": 50_000}
    simulation = simulate(2021, [(D(1955, 4, 20), inputs)])
    assert values(simulation, "ni_class_1_employee", 2021)[0] == 0
    assert values(simulation, "ni_class_2", 2021)[0] == pytest.approx(6.10, abs=0.01)
    assert values(simulation, "ni_class_4", 2021)[0] == pytest.approx(
        3_638.88, abs=0.01
    )
