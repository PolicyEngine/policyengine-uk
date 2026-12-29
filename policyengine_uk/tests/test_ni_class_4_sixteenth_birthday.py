"""Class 4 National Insurance in the tax year a person turns 16.

SI 2001/1004 reg 93(6) excepts "any person who at the beginning of the year of
assessment is under the age of 16". ni_class_4_liable treats everyone under 16
as having applied for the exception.

Worked case, 2025-26, profit of £30,000: 6% x (30,000 - 12,570) = £1,045.80 for
someone aged 16 on 6 April 2025, and nothing for someone who turns 16 a day
later.
"""

import datetime

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

# Tax year: lower and upper profits limits, main and additional rates.
LAW = {
    2015: (8_060, 42_385, 0.09, 0.02),
    2016: (8_060, 43_000, 0.09, 0.02),
    2017: (8_164, 45_000, 0.09, 0.02),
    2018: (8_424, 46_350, 0.09, 0.02),
    2019: (8_632, 50_000, 0.09, 0.02),
    2020: (9_500, 50_000, 0.09, 0.02),
    2021: (9_568, 50_270, 0.09, 0.02),
    2022: (11_908, 50_270, 0.0973, 0.0273),
    2023: (12_570, 50_270, 0.09, 0.02),
    2024: (12_570, 50_270, 0.06, 0.02),
    2025: (12_570, 50_270, 0.06, 0.02),
    2026: (12_570, 50_270, 0.06, 0.02),
}
COUNTRIES = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
D = datetime.date


def age_on(birth, day):
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))


def statutory(year, birth, profit):
    if age_on(birth, D(year, 4, 6)) < 16:
        return 0
    lower, upper, main, additional = LAW[year]
    return main * max(min(profit, upper) - lower, 0) + additional * max(
        profit - upper, 0
    )


def class_4(year, people, reform=None):
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, (birth, profit) in enumerate(people):
        situation["people"][f"p{i}"] = {
            "age": {year: age_on(birth, D(year, 10, 6))},
            "date_of_birth": {year: int(birth.strftime("%Y%m%d"))},
            "self_employment_income": {year: profit},
        }
        situation["benunits"][f"b{i}"] = {"members": [f"p{i}"]}
        situation["households"][f"h{i}"] = {
            "members": [f"p{i}"],
            "country": {year: COUNTRIES[i % 4]},
        }
    simulation = Simulation(situation=situation, reform=reform)
    return np.asarray(simulation.calculate("ni_class_4", year), dtype=float)


CASES = [
    # date of birth, profit, Class 4 in 2025-26
    (D(2009, 4, 5), 30_000, 1_045.80),
    (D(2009, 4, 6), 30_000, 1_045.80),  # 16 as the year begins
    (D(2009, 4, 7), 30_000, 0),
    (D(2009, 10, 6), 30_000, 0),
    (D(2009, 10, 7), 30_000, 0),
    (D(2009, 4, 5), 60_270, 2_462.00),  # 2,262 + 2% x 10,000
    (D(2009, 4, 5), 12_570, 0),
    (D(2009, 4, 5), 0, 0),
    (D(2009, 4, 5), -500, 0),
]


def test_class_4_starts_the_tax_year_after_a_sixteenth_birthday():
    result = class_4(2025, [case[:2] for case in CASES])
    np.testing.assert_allclose(result, [case[-1] for case in CASES], atol=0.01)


def test_class_4_is_due_the_next_year():
    result = class_4(2026, [(D(2009, 4, 7), 30_000), (D(2009, 10, 6), 30_000)])
    np.testing.assert_allclose(result, [1_045.80, 1_045.80], atol=0.01)


def test_parent_pays_and_child_does_not():
    situation = {
        "people": {
            "parent": {"age": {2025: 40}, "self_employment_income": {2025: 30_000}},
            "child": {
                "age": {2025: 16},
                "months_since_last_birthday": {2025: 3},
                "self_employment_income": {2025: 30_000},
            },
        },
        "benunits": {"b": {"members": ["parent", "child"]}},
        "households": {"h": {"members": ["parent", "child"]}},
    }
    result = Simulation(situation=situation).calculate("ni_class_4", 2025)
    np.testing.assert_allclose(result, [1_045.80, 0], atol=0.01)


def test_a_rate_reform_leaves_the_exception_alone():
    result = class_4(
        2025,
        [(D(2009, 4, 6), 30_000), (D(2009, 4, 7), 30_000)],
        reform={
            "gov.hmrc.national_insurance.class_4.contribution_scale[1].rate": {
                "2025": 0.12
            }
        },
    )
    np.testing.assert_allclose(result, [2_091.60, 0], atol=0.01)


@settings(
    max_examples=12,
    deadline=None,
    derandomize=True,
    suppress_health_check=list(HealthCheck),
)
@given(
    st.sampled_from(sorted(LAW)),
    st.lists(
        st.tuples(st.integers(-400, 400), st.integers(0, 90_000)),
        min_size=8,
        max_size=24,
    ),
)
def test_class_4_matches_the_age_on_6_april(year, drawn):
    people = [
        (D(year - 16, 4, 6) + datetime.timedelta(days=days), profit)
        for days, profit in drawn
    ]
    expected = [statutory(year, *person) for person in people]
    # A profit of £1,000 or less may be covered by the trading allowance, but
    # it is far below the lower profits limit either way.
    np.testing.assert_allclose(class_4(year, people), expected, atol=0.02)


def test_a_supplied_age_status_holds():
    situation = {
        "people": {
            "p": {
                "age": {2025: 15},
                "over_16": {2025: True},
                "self_employment_income": {2025: 30_000},
            }
        }
    }
    result = Simulation(situation=situation).calculate("ni_class_4", 2025)
    assert result[0] == pytest.approx(1_045.80, abs=0.01)
