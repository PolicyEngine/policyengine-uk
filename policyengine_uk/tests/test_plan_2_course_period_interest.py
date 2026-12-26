"""Plan 2 interest while a borrower is on the course (#3697).

Until the end of the tax year in which the borrower completes or leaves the
course, interest is RPI plus 3 points at any income: SI 2009/470 reg. 21A(2)(a),
and reg. 21A(3)(a) up to 5 April 2016. The caps still apply.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset

IN_COURSE_PERIOD = "is_in_plan_2_course_period"
# The average over each tax year of RPI to the March before the academic year.
RPI = {
    2015: (5 * 0.025 + 7 * 0.009) / 12,
    2016: (5 * 0.009 + 7 * 0.016) / 12,
    2025: (5 * 0.043 + 7 * 0.032) / 12,
    2026: (5 * 0.032 + 7 * 0.041) / 12,
}


def rates(year, borrowers, reform=None, together=False):
    """student_loan_interest_rate, in per cent, of people in one simulation, who
    live alone or, with ``together``, as families that share one home."""
    people = {
        f"person {n}": {
            name: value if isinstance(value, dict) else {year: value}
            for name, value in {
                "age": 22,
                "student_loan_plan": "PLAN_2",
                **borrower,
            }.items()
        }
        for n, borrower in enumerate(borrowers)
    }
    families = {name: {"members": [name]} for name in people}
    homes = {"home": {"members": list(people)}} if together else families
    situation = {"people": people, "benunits": families, "households": homes}
    simulation = Simulation(situation=situation, reform=reform)
    return 100 * simulation.calculate("student_loan_interest_rate", year)


def close(expected):
    return pytest.approx(expected, abs=1e-5)


@pytest.mark.parametrize(
    "year, pay, in_period, later",
    [
        # A course completed in July 2015. RPI was 2.5% for five months and 0.9%
        # for seven. In 2015-16 the extra didn't depend on income.
        (2015, 25_000, 4.566667, 1.566667),
        # Between the thresholds: 3 x 20,660 / 22,775 points are added later.
        (2025, 49_130, 6.658333, 3.658333 + 3 * 20_660 / 22_775),
        # Under the lower threshold of £28,470, at it, £1 over it, and with none.
        (2025, 20_000, 6.658333, 3.658333),
        (2025, 28_470, 6.658333, 3.658333),
        (2025, 28_471, 6.658333, 3.658333 + 3 / 22_775),
        (2025, 0, 6.658333, 3.658333),
        # At the higher threshold the two are equal.
        (2025, 51_245, 6.658333, 6.658333),
    ],
)
def test_rpi_plus_3_points_at_any_income(year, pay, in_period, later):
    borrower = {"employment_income": pay}
    result = rates(
        year,
        [
            {**borrower, IN_COURSE_PERIOD: True},
            {**borrower, IN_COURSE_PERIOD: False},
            borrower,
        ],
    )

    if year == 2015:
        unknown = 100 * RPI[year] + 3 * 4_000 / 28_130
    else:
        unknown = 100 * RPI[year] + 3 * np.clip((pay - 28_470) / 20_660, 0, 1)
    assert result == close([in_period, later, unknown])


@pytest.mark.parametrize("together", [False, True])
def test_only_the_person_with_the_input_is_charged_it(together):
    pay = {"employment_income": 25_000}
    for year, extra_unknown in (
        (2015, 3 * 4_000 / 28_130),
        (2016, 3 * 4_000 / 28_130),
        (2025, 0),
    ):
        rpi = 100 * RPI[year]
        entered = {**pay, IN_COURSE_PERIOD: True}
        first = rates(year, [entered, pay], together=together)
        assert first == close([rpi + 3, rpi + extra_unknown])
        second = rates(year, [pay, entered], together=together)
        assert second == close([rpi + extra_unknown, rpi + 3])


@pytest.mark.parametrize("pay", [0, 29_385, 29_386, 100_000])
def test_the_6_per_cent_cap_covers_the_course_period_at_any_income(pay):
    # Reg. 21A(4A) names para. (2)(a): 6.2% to August 2026, then 6% in place of 7.1%.
    borrower = {"employment_income": pay, IN_COURSE_PERIOD: True}
    assert rates(2026, [borrower]) == close([(5 * 6.2 + 7 * 6) / 12])


def test_an_entry_for_one_year_does_not_carry_over():
    borrower = {
        "age": {year: year - 1993 for year in (2015, 2016)},
        "student_loan_plan": {year: "PLAN_2" for year in (2015, 2016)},
        "employment_income": {year: 25_000 for year in (2015, 2016)},
        IN_COURSE_PERIOD: {2015: True},
    }
    assert rates(2015, [borrower]) == close([4.566667])
    # No answer in 2016-17 retains the previous £49,130 threshold.
    assert rates(2016, [borrower]) == close([1.308333 + 3 * 4_000 / 28_130])
    left = {**borrower, IN_COURSE_PERIOD: {2015: True, 2016: False}}
    assert rates(2016, [left]) == close([1.308333 + 0.6])
    both_years = {**borrower, IN_COURSE_PERIOD: {2015: True, 2016: True}}
    assert rates(2016, [both_years]) == close([4.308333])


def test_an_entry_in_a_dataset_does_not_carry_over():
    # The later years of a single-year dataset are copies of its year. The first
    # borrower is in the course period in 2025-26 only; the second never is.
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [22, 22],
                "employment_income": [20_000.0, 20_000.0],
                "student_loan_plan": ["PLAN_2", "PLAN_2"],
                IN_COURSE_PERIOD: [True, False],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [1.0, 1.0],
                "region": ["LONDON", "LONDON"],
                "tenure_type": ["RENT_PRIVATELY", "RENT_PRIVATELY"],
                "rent": [12_000.0, 12_000.0],
                "council_tax": [1_800.0, 1_800.0],
            }
        ),
        fiscal_year=2025,
    )
    simulation = Simulation(dataset=dataset)

    def rate(year):
        return 100 * np.array(simulation.calculate("student_loan_interest_rate", year))

    assert rate(2025) == close([6.658333, 3.658333])
    assert rate(2026) == close([3.725, 3.725])
    for year in (2027, 2028):
        in_period, never = rate(year)
        assert in_period == never


@pytest.mark.parametrize("plan", ["NONE", "PLAN_1", "PLAN_4", "PLAN_5", "POSTGRADUATE"])
def test_other_plans_keep_their_rates(plan):
    borrower = {"employment_income": 25_000, "student_loan_plan": plan}
    with_input, without = rates(2025, [{**borrower, IN_COURSE_PERIOD: True}, borrower])
    assert with_input == without


def test_reforming_each_upper_threshold_separately():
    path = "gov.hmrc.student_loans.interest_rates.plan_2."
    pay = {"employment_income": 49_130}
    borrowers = [pay, {**pay, IN_COURSE_PERIOD: False}]
    rpi = 100 * RPI[2025]
    # At £69,790 the new range is twice the £20,660 above the lower limit.
    for name, extras in (
        ("upper_threshold", [1.5, 3 * 20_660 / 22_775]),
        ("post_course_upper_threshold", [3, 1.5]),
    ):
        result = rates(2025, borrowers, reform={path + name: {"2025": 69_790}})
        assert result == close(rpi + np.array(extras))


def test_each_period_has_its_own_rate_to_reform():
    path = "gov.hmrc.student_loans.interest_rates.plan_2."
    borrowers = [
        {"employment_income": 60_000, IN_COURSE_PERIOD: True},
        {"employment_income": 60_000},
        {"employment_income": 60_000, IN_COURSE_PERIOD: False},
    ]
    rpi = 100 * RPI[2025]
    for name, expected in (
        ("course_period_additional_rate", [rpi + 1, rpi + 3, rpi + 3]),
        ("additional_rate", [rpi + 3, rpi + 1, rpi + 3]),
        ("post_course_additional_rate", [rpi + 3, rpi + 3, rpi + 1]),
    ):
        result = rates(2025, borrowers, reform={path + name: {"2025": 0.01}})
        np.testing.assert_allclose(result, expected, rtol=0, atol=1e-5)
