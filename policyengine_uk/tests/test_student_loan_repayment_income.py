"""The income that student loan repayments are worked out on (#3696).

Education (Student Loans) (Repayment) Regulations 2009 (SI 2009/470):

- Payroll takes 9% (6% on a postgraduate loan) of each month's Class 1 earnings
  over a twelfth of the threshold, and drops the pence (regs. 41 and 44).
- A borrower who files a tax return owes 9% (6%) of the year's total income over
  the threshold, less pension contributions that get tax relief (reg. 29(4)).
  The return collects what that is above the payroll deductions (reg. 31(1)(b)).
  Where the deductions are more they stand: they are paid back only to a borrower
  whose earnings for the year are within the threshold (reg. 20(4)). So a borrower
  with both repays the larger of the two in the year.

Here a borrower with a trading profit, or a trading loss set against other income,
files, and everyone else repays through payroll. test_student_loan_tax_return.py has
the other reasons to file.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

FILES = "student_loan_repaid_through_tax_return"
REGIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")


def simulate(borrowers, year=2026, reform=None, region="LONDON"):
    """Each borrower lives alone. All are in one simulation."""
    people, groups, homes = {}, {}, {}
    for n, inputs in enumerate(borrowers):
        inputs = {"age": 38, "student_loan_plan": "PLAN_5", **inputs}
        people[f"person {n}"] = {key: {year: value} for key, value in inputs.items()}
        groups[f"family {n}"] = {"members": [f"person {n}"]}
        homes[f"home {n}"] = {"members": [f"person {n}"], "region": {year: region}}
    situation = {"people": people, "benunits": groups, "households": homes}
    return Simulation(situation=situation, reform=reform)


def repayments(borrowers, year=2026, **options):
    simulation = simulate(borrowers, year, **options)
    return np.asarray(simulation.calculate("student_loan_repayment", year), float)


def pay(amount, **inputs):
    return {"employment_income": amount, **inputs}


def profit(amount, **inputs):
    return {"self_employment_income": amount, **inputs}


def close(expected):
    return pytest.approx(expected, abs=0.005)


def test_the_households_of_the_issue():
    """Plan 2's threshold in 2025-26 is £28,470, and Plan 1's £26,065. In 2027-28
    Plan 1's is £28,005 and the postgraduate one £21,000."""
    in_2025 = [
        profit(
            35_000, personal_pension_contributions=4_000, student_loan_plan="PLAN_2"
        ),
        profit(
            100_000, personal_pension_contributions=60_000, student_loan_plan="PLAN_1"
        ),
        pay(40_000, savings_interest_income=9_000, student_loan_plan="PLAN_1"),
        pay(26_000, private_pension_income=60_000, student_loan_plan="PLAN_1"),
    ]
    assert repayments(in_2025, 2025) == close([227.70, 1_254.15, 1_248, 0])
    in_2027 = [
        pay(30_000, student_loan_plan="PLAN_1"),
        pay(21_120, student_loan_plan="POSTGRADUATE"),
    ]
    assert repayments(in_2027, 2027) == close([168, 0])


# Payroll


@pytest.mark.parametrize("region", REGIONS)
def test_only_pay_counts_through_payroll(region):
    """Plan 5: £15,000 over is £112.50 a month, so 12 x £112."""
    others = {
        "private_pension_income": 9_000,
        "state_pension": 9_000,
        "savings_interest_income": 9_000,
        "dividend_income": 9_000,
        "property_income": 2_500,
        "miscellaneous_income": 2_400,
        "carers_allowance": 9_000,
    }
    borrowers = [pay(40_000), *(pay(40_000, **{name: n}) for name, n in others.items())]
    assert repayments(borrowers, region=region) == close([1_344] * len(borrowers))
    without_pay = [
        {name: 60_000} for name in ("private_pension_income", "state_pension")
    ]
    assert repayments(without_pay, region=region) == close([0] * 2)


def test_nothing_comes_off_class_1_earnings():
    borrowers = [
        pay(40_000, employee_pension_contributions=4_000),
        pay(40_000, personal_pension_contributions=4_000),
        pay(40_000, employment_expenses=2_000),
        pay(40_000, payroll_giving=2_000),
    ]
    assert repayments(borrowers) == close([1_344] * 4)


def test_statutory_pay_counts_with_wages():
    """£27,000 and £3,000 is £30,000: £37.50 a month over £25,000."""
    names = (
        "statutory_sick_pay",
        "statutory_maternity_pay",
        "statutory_paternity_pay",
    )
    borrowers = [pay(27_000, **{name: 3_000}) for name in names]
    assert repayments(borrowers) == close([444] * 3)


def test_salary_sacrifice_over_2000_counts_from_2029():
    """National Insurance Contributions (Employer Pensions Contributions) Act 2026
    makes it Class 1 earnings. Plan 2's threshold is £29,385 in both years: £615
    over is £4.61 a month, and £4,615 over is £34.61. In 2029-30 the model takes
    £48 off this pay too, as employers' cost of that change, so £34.25."""
    borrowers = [
        pay(
            30_000,
            pension_contributions_via_salary_sacrifice=amount,
            student_loan_plan="PLAN_2",
        )
        for amount in (0, 2_000, 6_000)
    ]
    assert repayments(borrowers, 2028) == close([48, 48, 48])
    assert repayments(borrowers, 2029) == close([48, 48, 408])


@pytest.mark.parametrize(
    "plan, step", [("PLAN_5", 400), ("POSTGRADUATE", 200)], ids=["9%", "6%"]
)
def test_a_deduction_of_whole_pounds_stays_whole(plan, step):
    """£400 over a 9% threshold is exactly £3 a month, and a penny less is £2.99.
    £200 over a 6% threshold is exactly £1."""
    threshold = {"PLAN_5": 25_000, "POSTGRADUATE": 21_000}[plan]
    monthly = {"PLAN_5": 3, "POSTGRADUATE": 1}[plan]
    steps = range(1, 151)
    at = [pay(threshold + step * n, student_loan_plan=plan) for n in steps]
    under = [pay(threshold + step * n - 0.01, student_loan_plan=plan) for n in steps]
    due = [12 * monthly * n for n in steps]
    assert repayments(at) == close(due)
    assert repayments(under) == close([amount - 12 for amount in due])


@pytest.mark.parametrize("year", [2015, 2018, 2021, 2024, 2026])
def test_payroll_deductions_in_whole_numbers(year):
    """The same sum in whole pence, for Plan 1 pay around and above the threshold. Until
    2022-23 pay over £100,000 meant a tax return."""
    threshold = {2015: 17_335, 2018: 18_330, 2021: 19_895, 2024: 24_990, 2026: 26_900}[
        year
    ]
    amounts = [threshold + extra for extra in (-500, 0, 133, 134, 1_000)]
    amounts += list(range(15_000, 100_000, 997))
    borrowers = [pay(amount, student_loan_plan="PLAN_1") for amount in amounts]
    due = [12 * (9 * max(0, amount - threshold) // 1_200) for amount in amounts]
    assert repayments(borrowers, year) == close(due)


def test_a_balance_still_limits_the_year():
    borrowers = [
        pay(40_000, student_loan_balance=balance) for balance in (500, 1_343, 1_345)
    ]
    borrowers.append(profit(40_000, student_loan_balance=1_345))
    assert repayments(borrowers) == close([500, 1_343, 1_344, 1_345])


# Tax returns


def test_pension_contributions_come_off_once():
    """Pay of £20,000 and a profit of £20,000 are £15,000 over: £1,350. A £4,000
    contribution takes off £360, however it is relieved. Pay is after salary
    sacrifice already."""
    both = pay(20_000, self_employment_income=20_000)
    borrowers = [
        both,
        {**both, "personal_pension_contributions": 4_000},
        {**both, "employee_pension_contributions": 4_000},
        {
            **both,
            "personal_pension_contributions": 2_000,
            "employee_pension_contributions": 2_000,
        },
        {**both, "pension_contributions_via_salary_sacrifice": 4_000},
        {**both, "employer_pension_contributions": 4_000},
    ]
    assert repayments(borrowers) == close([1_350, 990, 990, 990, 1_350, 1_350])


def test_contributions_without_relief_stay_in():
    """No relief from age 75 (FA 2004 s. 188(3)(a)), nor above earnings (s. 190).
    The second has £5,000 of profit and £40,000 of dividends: 9% of £15,000."""
    borrowers = [
        profit(40_000, personal_pension_contributions=4_000, age=age)
        for age in (74, 75)
    ]
    borrowers.append(
        profit(5_000, dividend_income=40_000, personal_pension_contributions=10_000)
    )
    assert repayments(borrowers) == close([990, 1_350, 1_350])


def test_payroll_giving_comes_off_total_income():
    """Pay of £30,000 less £1,000, and a profit of £10,000: 9% of £14,000."""
    borrower = pay(30_000, payroll_giving=1_000, self_employment_income=10_000)
    assert repayments([borrower]) == close([1_260])


def test_pensions_and_large_unearned_income_count():
    """£30,000 of profit. A £5,000 pension counts, and so does interest over
    £2,000, all of it (reg. 29(4)(c) and (5)(a))."""
    borrowers = [
        profit(30_000, private_pension_income=5_000),
        profit(30_000, savings_interest_income=2_000),
        profit(30_000, savings_interest_income=2_001),
    ]
    assert repayments(borrowers) == close([900, 450, 630.09])


# Payroll and a tax return together


def test_payroll_deductions_stand_where_a_return_gives_less():
    """Plan 2 in 2025-26, over £28,470. Payroll takes 12 x £236 on £60,000 of pay
    and 12 x £86 on £40,000. The returns give £1,172.70, £812.70 and £137.70."""
    borrowers = [
        pay(
            60_000, self_employment_income=1_500, personal_pension_contributions=20_000
        ),
        pay(60_000, personal_pension_contributions=20_000),
        pay(40_000, self_employment_income=1_500, employee_pension_contributions=4_000),
        pay(40_000, trading_loss=10_000),
    ]
    plan_2 = [{**one, "student_loan_plan": "PLAN_2"} for one in borrowers]
    simulation = simulate(plan_2, 2025)
    assert simulation.calculate(FILES, 2025).tolist() == [True, False, True, True]
    assert repayments(plan_2, 2025) == close([2_832, 2_832, 1_032, 1_032])


@pytest.mark.parametrize("region", REGIONS)
def test_each_side_of_the_point_where_the_two_are_equal(region):
    """Pay of £37,000 is £12,000 over: £90 a month, £1,080 a year. With £1,500 of
    profit the return gives the same after £1,500 of pension contributions."""
    borrowers = [
        pay(37_000, self_employment_income=1_500, personal_pension_contributions=paid)
        for paid in (1_400, 1_500, 1_600)
    ]
    assert repayments(borrowers, region=region) == close([1_089, 1_080, 1_080])


def test_a_balance_limits_the_larger_of_the_two():
    borrower = pay(
        37_000, self_employment_income=1_500, personal_pension_contributions=9_000
    )
    borrowers = [{**borrower, "student_loan_balance": n} for n in (1_079, 1_081)]
    assert repayments(borrowers) == close([1_079, 1_080])


# Which of the two


def test_a_profit_over_the_trading_allowance_means_a_tax_return():
    """£30,000 of pay: £444 through payroll. A profit of £1,000 is exempt, and one
    of £1,001 is taxed whole: 9% of £6,001 in the year."""
    borrowers = [pay(30_000, self_employment_income=n) for n in (0, 1_000, 1_001)]
    simulation = simulate(borrowers)
    assert simulation.calculate(FILES, 2026).tolist() == [False, False, True]
    assert repayments(borrowers) == close([444, 444, 540.09])


def test_a_profit_that_old_losses_cover_still_means_a_tax_return():
    borrower = pay(30_000, self_employment_income=10_000, loss_relief=10_000)
    assert repayments([borrower]) == close([450])


def test_a_relieved_trading_loss_means_a_tax_return():
    """Relief is claimed on the return. For £30,000 of pay less £3,000 that gives
    £180, and payroll took £444. For £20,000 of pay and a £20,000 pension less
    £3,000 it gives 9% of £12,000, and payroll took nothing."""
    borrowers = [
        pay(30_000, trading_loss=3_000),
        pay(20_000, private_pension_income=20_000, trading_loss=3_000),
    ]
    assert simulate(borrowers).calculate(FILES, 2026).all()
    assert repayments(borrowers) == close([444, 1_080])


def test_hmrcs_own_examples():
    """CSLM17060: £6,055 a month in 2016-17 is £413 a month. HMRC cuts the monthly
    threshold to £1,457, a penny figure the regulation doesn't have; the result
    is the same. CSLM18025: £2,075 a month is £55."""
    borrowers = [
        pay(12 * month, student_loan_plan="PLAN_1") for month in (6_055, 2_075)
    ]
    assert repayments(borrowers, 2016) == close([12 * 413, 12 * 55])


def test_each_person_in_a_home_is_taken_alone():
    """A trader, an employee and their grown child, who has a pension and pay. The
    employee's dividends are under the £10,000 for which they would have to file."""
    year = 2026
    inputs = {
        "trader": profit(40_000, personal_pension_contributions=4_000),
        "employee": pay(40_000, dividend_income=9_000),
        "child": pay(30_000, private_pension_income=20_000, age=24),
    }
    people = {
        name: {
            key: {year: value}
            for key, value in {
                "age": 50,
                "student_loan_plan": "PLAN_5",
                **own,
            }.items()
        }
        for name, own in inputs.items()
    }
    situation = {
        "people": people,
        "benunits": {
            "couple": {"members": ["trader", "employee"]},
            "child": {"members": ["child"]},
        },
        "households": {"home": {"members": list(people)}},
    }
    result = Simulation(situation=situation).calculate("student_loan_repayment", year)
    assert result == close([990, 1_344, 444])


def test_plan_2_interest_follows_the_same_income():
    """Reg. 21A(11): earnings through payroll, and total income for someone who
    files, once they have said that their course is over. Each has the rate of a
    borrower with that much pay and nothing else, £1,000 over the lower threshold of
    £29,385 in 2026-27 or exactly on it."""
    over = [
        pay(30_385),
        pay(30_385, private_pension_income=60_000),
        profit(35_385, personal_pension_contributions=5_000),
        pay(20_000, self_employment_income=10_385),
    ]
    at = [pay(29_385), pay(29_385, savings_interest_income=9_000)]
    plan_2 = {"student_loan_plan": "PLAN_2", "in_plan_2_course_period": False}
    borrowers = [{**one, **plan_2} for one in over + at]
    rates = simulate(borrowers).calculate("plan_2_interest_rate", 2026)
    assert rates[1:4] == pytest.approx(rates[0], abs=1e-8)
    assert rates[5] == pytest.approx(rates[4], abs=1e-8)
    assert rates[0] > rates[4] + 0.001


def test_uk_holiday_let_profit_on_return():
    """Reg. 29(4)(c), (5)(b): 9% of £32,000 less £24,990 in both cases."""
    borrower = pay(
        30_000,
        age=35,
        student_loan_plan="PLAN_1",
        student_loan_balance=40_000,
        files_tax_return=True,
        property_income=2_000,
        uk_furnished_holiday_let_profit=2_000,
    )
    assert repayments(
        [borrower, dict(borrower, savings_interest_income=1_000)], 2024
    ) == pytest.approx([630.90, 630.90], abs=0.001)


@pytest.mark.parametrize("year, threshold", [(2024, 24_990), (2025, 26_065)])
def test_holiday_let_and_other_unearned_income(year, threshold):
    borrowers, expected = [], []
    for amount in (1_999.99, 2_000, 2_000.01, 2_001):
        for ordinary, holiday, interest in (
            (amount, 0, 0),
            (0, amount, 0),
            (0, 2_000, amount),
            (1_000, 2_000, amount - 1_000),
        ):
            borrowers.append(
                pay(
                    30_000,
                    student_loan_plan="PLAN_1",
                    files_tax_return=True,
                    property_income=ordinary + holiday,
                    uk_furnished_holiday_let_profit=holiday,
                    savings_interest_income=interest,
                )
            )
            # FA 2025 Sch. 5: from 2025-26 the whole rent is ordinary.
            counted = holiday if year == 2024 else 0
            other = ordinary + interest + (holiday if year == 2025 else 0)
            if other > 2_000:
                counted += other
            expected.append(0.09 * (30_000 + counted - threshold))
    assert repayments(borrowers, year) == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("region", REGIONS)
def test_holiday_let_plan_thresholds_and_caps(region):
    borrowers, expected = [], []
    for plan, threshold, rate in (
        ("PLAN_1", 24_990, 0.09),
        ("PLAN_2", 27_295, 0.09),
        ("PLAN_4", 31_395, 0.09),
        ("POSTGRADUATE", 21_000, 0.06),
    ):
        for excess in (-0.01, 0, 0.01, 2_000):
            borrowers.append(
                pay(
                    threshold - 2_000 + excess,
                    student_loan_plan=plan,
                    files_tax_return=True,
                    property_income=2_000,
                    uk_furnished_holiday_let_profit=2_000,
                )
            )
            expected.append(rate * max(0, excess))
    # Plan 5 repayments do not start until 2026.
    borrowers.append(dict(borrowers[-1], student_loan_plan="PLAN_5"))
    expected.append(0)
    for balance in (179.99, 180, 180.01):
        borrowers.append(dict(borrowers[3], student_loan_balance=balance))
        expected.append(min(180, balance))
    actual = repayments(borrowers, 2024, region=region)
    assert actual == pytest.approx(expected, abs=0.001)
    assert np.all(actual[2:16:4] > 0)


def test_holiday_let_profit_bounded_by_taxable_property_profit():
    cases = [
        pay(
            30_000,
            student_loan_plan="PLAN_1",
            files_tax_return=True,
            property_income=rent,
            uk_furnished_holiday_let_profit=profit,
        )
        for rent, profit in (
            (-500, 2_000),
            (2_000, -1),
            (2_000, 0),
            (2_000, 0.01),
            (2_000, 1_999.99),
            (2_000, 2_000),
            (2_000, 2_000.01),
            (2_000, 4_000),
        )
    ]
    counted = [0, 0, 0, 0.01, 1_999.99, 2_000, 2_000, 2_000]
    assert repayments(cases, 2024) == pytest.approx(
        [0.09 * (5_010 + amount) for amount in counted], abs=0.001
    )


def test_holiday_let_plan_2_interest_after_course():
    # Reg. 21A(11): £32,000 counts just as for £32,000 of pay.
    borrower = pay(30_000, student_loan_plan="PLAN_2", files_tax_return=True)
    rent = dict(borrower, property_income=2_000)
    holiday = dict(rent, uk_furnished_holiday_let_profit=2_000)
    for answered in (False, True):
        cases = [holiday, rent, dict(borrower, employment_income=32_000)]
        if answered:
            cases = [dict(case, in_plan_2_course_period=False) for case in cases]
        rates = simulate(cases, 2018).calculate("plan_2_interest_rate", 2018)
        assert rates[0] == pytest.approx(rates[2 if answered else 1], abs=1e-8)
        assert rates[2] > rates[1]
