"""The higher income threshold for Plan 2 student loan interest (#3697).

After the course, interest is RPI plus 3 x (I - L) / (H - L) points, where I is
income, L the lower threshold and H the higher one (SI 2009/470 reg. 21A(10)).
Both thresholds belong to tax years, and change on 6 April.
"""

import math

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

# The lower and the higher threshold in each tax year:
# 2016-17 to 2018-19, 2022-23: reg. 21A(12) and (13) as in force on 6 April.
# 2019-20: https://webarchive.nationalarchives.gov.uk/ukgwa/20190301124528mp_/https://www.slc.co.uk/media/latest-news/changes-to-interest-rates-and-thresholds.aspx
# 2020-21: https://www.gov.uk/government/news/student-loans-interest-and-repayment-threshold-announcement
# 2021-22: https://www.gov.uk/government/news/student-loans-interest-rates-and-repayment-threshold-announcement
# 2023-24 and 2024-25: reg. 21AA(1)(a). 2025-26: £49,130 raised by RPI of 4.3%
# and rounded up to £5. 2026-27: £51,245 raised by 3.2% in the same way.
# 2027-28 to 2029-30: SI 2026/1175 reg. 2.
THRESHOLDS = {
    2016: (21_000, 41_000),
    2017: (21_000, 41_000),
    2018: (25_000, 45_000),
    2019: (25_725, 46_305),
    2020: (26_575, 47_835),
    2021: (27_295, 49_130),
    2022: (27_295, 49_130),
    2023: (27_295, 49_130),
    2024: (27_295, 49_130),
    2025: (28_470, 51_245),
    2026: (29_385, 52_885),
    2027: (29_385, 52_885),
    2028: (29_385, 52_885),
    2029: (29_385, 52_885),
}


def interest_rates(year, pay, reform=None, income="employment_income"):
    """student_loan_interest_rate of Plan 2 borrowers who live alone."""
    people = {
        str(i): {
            "age": {year: 38},
            "student_loan_plan": {year: "PLAN_2"},
            "is_in_plan_2_course_period": {year: False},
            income: {year: amount},
        }
        for i, amount in enumerate(pay)
    }
    groups = {name: {"members": [name]} for name in people}
    return Simulation(
        situation={"people": people, "benunits": groups, "households": groups},
        reform=reform,
    ).calculate("student_loan_interest_rate", year)


def rates_without_rpi(year, pay):
    # With RPI at zero, no cap reaches the rate and only the extra is left.
    rpi = "gov.hmrc.student_loans.interest_rates.rpi_to_march"
    # The rate in April to August is the previous September's.
    reform = {rpi: {str(year - 1): 0, str(year): 0}}
    # From 2029-30 the model lowers pay a little, for the limit on salary
    # sacrifice. Taxable pay is entered here, so that each income is exact.
    return interest_rates(year, pay, reform, income="taxable_employment_income")


def assert_extra_runs_between(year, lower, higher):
    pay = [lower, lower + 1, (lower + higher) / 2, higher - 1, higher, higher + 1]
    step = 0.03 / (higher - lower)
    np.testing.assert_allclose(
        rates_without_rpi(year, pay),
        [0, step, 0.015, 0.03 - step, 0.03, 0.03],
        rtol=0,
        atol=1e-8,
    )


@pytest.mark.parametrize("year", THRESHOLDS)
def test_the_extra_reaches_3_points_at_the_years_higher_threshold(year):
    assert_extra_runs_between(year, *THRESHOLDS[year])


def test_both_thresholds_rise_with_rpi_from_april_2030():
    # Reg. 21AA(1)(b) and Sch. 1A para. 2(1)(b), as SI 2026/1175 leaves them. The
    # model has calendar-year RPI, so April 2030 takes the growth of 2029.
    growth = system.parameters.gov.economic_assumptions.yoy_growth.obr.rpi("2029-01-01")
    lower, higher = (
        5 * math.ceil(threshold * (1 + growth) / 5) for threshold in THRESHOLDS[2029]
    )
    assert higher > 52_885
    assert_extra_runs_between(2030, lower, higher)


@pytest.mark.parametrize(
    "year, pay, expected",
    [
        # RPI: 3.2% for five months and 4.1% for seven, 3.725% on average. The
        # extra: 3 x (43,480.70 - 29,385) / 23,500 = 1.7995 points.
        (2026, 43_480.70, 0.0552445),
        # 3 x 10,615 / 23,500 = 1.3551 points.
        (2026, 40_000, 0.0508011),
        # September's rate is under the 6% cap at £44,268 (4.1 + 1.89996) and over
        # it at £44,269 (4.1 + 1.90009), where the last seven months get 6%.
        (2026, 44_268, (5 * 0.032 + 7 * 0.041) / 12 + 0.03 * 14_883 / 23_500),
        (2026, 44_269, (5 * (0.032 + 0.03 * 14_884 / 23_500) + 7 * 0.06) / 12),
        # RPI: 4.3% and 3.2%, 3.6583%. The extra: 3 x 20,660 / 22,775 = 2.7214.
        (2025, 49_130, 0.0637974),
        # RPI: 0.9% and 1.6%, 1.3083%. At the higher threshold: 3 points.
        (2016, 41_000, 0.0430833),
        # RPI: 3.1% and 3.3%, 3.2167%. At the higher threshold: 3 points.
        (2018, 45_000, 0.0621667),
    ],
)
def test_the_rate_uses_the_same_years_higher_threshold(year, pay, expected):
    assert interest_rates(year, [pay])[0] == pytest.approx(expected, abs=1e-7)


def test_interest_did_not_depend_on_income_before_april_2016():
    # Reg. 21A(3)(b), to 5 April 2016: RPI alone at any income. It was 2.5% for
    # five months of 2015-16 and 0.9% for seven.
    rates = interest_rates(2015, [10_000, 21_001, 41_000, 60_000])
    np.testing.assert_allclose(rates, (5 * 0.025 + 7 * 0.009) / 12, rtol=0, atol=1e-8)
