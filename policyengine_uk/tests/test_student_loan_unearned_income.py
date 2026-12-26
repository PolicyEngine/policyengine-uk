"""Student loan repayments leave out unearned income of £2,000 or less a year.

Education (Student Loans) (Repayment) Regulations 2009 (SI 2009/470) reg.
29(4)(c) and (5). Over £2,000, all of it counts. Employment and Support
Allowance and Incapacity Benefit never count (reg. 29(4)(d) and (g)). The Plan 2
interest rate depends on the same income (reg. 21A(11)).

These rules are for a borrower who files a tax return, so each borrower here does.
One who repays through payroll is in test_student_loan_repayment_income.py.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

UNEARNED = (
    "taxable_property_income",
    "taxable_savings_interest_income",
    "taxable_dividend_income",
    "taxable_miscellaneous_income",
    "jsa_contrib_reported",
)


def calculate(borrowers, year=2026, variable="student_loan_repayment", **options):
    """A result for each borrower. Each lives alone, in one simulation."""
    region = options.pop("region", "NORTH_WEST")
    people, groups, homes = {}, {}, {}
    for n, inputs in enumerate(borrowers):
        inputs = {
            "age": 35,
            "student_loan_plan": "PLAN_5",
            "files_tax_return": True,
            **inputs,
        }
        people[f"person {n}"] = {key: {year: value} for key, value in inputs.items()}
        groups[f"family {n}"] = {"members": [f"person {n}"]}
        homes[f"home {n}"] = {"members": [f"person {n}"], "region": {year: region}}
    situation = {"people": people, "benunits": groups, "households": homes}
    result = Simulation(situation=situation, **options).calculate(variable, year)
    return np.asarray(result, dtype=float)


def pay(amount=30_000, **inputs):
    return {"employment_income": amount, **inputs}


def close(expected):
    return pytest.approx(expected, abs=0.002)


def test_a_trader_with_dividends_of_2000():
    """Plan 5, 2026/27: £25,000 of profit is at the threshold, so nothing is due."""
    borrower = {
        "self_employment_income": 25_000,
        "dividend_income": 2_000,
        "student_loan_balance": 30_000,
    }
    assert calculate([borrower]) == close([0])


def test_hmrcs_own_examples():
    """CSLM16035, on the Plan 1 threshold of £17,495 in 2016/17: 9% of £605 where
    the unearned income is £2,100, and nothing where it is £1,990. Then £17,000
    of earnings, with which £1,990 would pass the threshold."""
    borrowers = [
        pay(earnings, savings_interest_income=interest, student_loan_plan="PLAN_1")
        for earnings, interest in ((15_000, 1_990), (16_000, 2_100), (17_000, 1_990))
    ]
    assert calculate(borrowers, 2016) == close([0, 54.45, 0])


@pytest.mark.parametrize("source", UNEARNED)
def test_each_source_at_the_limit(source):
    """£30,000 of pay: 9% of £5,000 is £450. Over the limit all of it counts."""
    amounts = (0, 1, 1_999, 2_000, 2_000.01, 2_001, 5_000)
    due = [450, 450, 450, 450, 630.0009, 630.09, 900]
    assert calculate([pay(**{source: amount}) for amount in amounts]) == close(due)


def test_sources_count_together():
    borrowers = [
        pay(dividend_income=first, savings_interest_income=second)
        for first, second in ((1_000, 1_000), (1_000, 1_000.01), (1_500, 1_500))
    ]
    # A loss on one source is nil, not a deduction from another.
    borrowers.append(
        pay(dividend_income=2_001, miscellaneous_income=-500, property_income=-500)
    )
    assert calculate(borrowers) == close([450, 630.0009, 720, 630.09])


def test_five_sources_reach_the_limit_together():
    """£400 in each, and then a penny more in one."""
    borrowers = [
        pay(**{name: 400 for name in UNEARNED}),
        pay(**{name: 400 for name in UNEARNED[1:]}, taxable_property_income=400.01),
    ]
    assert calculate(borrowers) == close([450, 630.0009])


def test_taxed_pensions_and_benefits_are_not_unearned():
    """Pensions and Carer's Allowance are charged by ITEPA 2003 (reg. 29(5)(a))."""
    sources = ("private_pension_income", "state_pension", "carers_allowance")
    assert calculate([pay(**{name: 1_000}) for name in sources]) == close([540] * 3)


def test_esa_and_incapacity_benefit_never_count():
    borrowers = [
        pay(esa_contrib_reported=5_000),
        pay(incapacity_benefit=5_000),
        # They don't use up the £2,000, and leave more than £2,000 counted.
        pay(esa_contrib_reported=5_000, dividend_income=2_000),
        pay(esa_contrib_reported=5_000, dividend_income=3_000),
    ]
    assert calculate(borrowers) == close([450, 450, 450, 720])


@pytest.mark.parametrize(
    "benefit", ["jsa_contrib_reported", "esa_contrib_reported", "incapacity_benefit"]
)
def test_a_benefit_below_zero_counts_as_nil(benefit):
    """£30,000 of profit is £450, and £639 with £2,100 of dividends. A benefit of
    -£500 neither lowers income nor brings the dividends under £2,000. Nor does it
    make an award of Carer's Allowance, which would count."""
    amounts = (0, 2_000, 2_000.01, 2_100)
    borrowers = [
        {"self_employment_income": 30_000, "dividend_income": dividends, benefit: -500}
        for dividends in amounts
    ]
    assert calculate(borrowers) == close([450, 450, 630.0009, 639])
    plan_2 = [
        {
            **one,
            "student_loan_plan": "PLAN_2",
            "in_plan_2_course_period": False,
            benefit: value,
        }
        for one in borrowers
        for value in (-500, 0)
    ]
    rates = calculate(plan_2, variable="plan_2_interest_rate")
    assert (rates[::2] == rates[1::2]).all()


@pytest.mark.parametrize("region", ["NORTH_WEST", "SCOTLAND"])
@pytest.mark.parametrize("year", [2022, 2026])
def test_a_benefit_below_zero_is_no_carers_award(region, year):
    """The overlap rule took -£500 off an award of nil, which left £500."""
    benefits = ("jsa_contrib_reported", "esa_contrib_reported")
    borrowers = [{benefit: -500} for benefit in benefits]
    for award in (
        "carers_allowance",
        "carer_support_payment",
        "scottish_carer_supplement",
    ):
        assert (calculate(borrowers, year, award, region=region) == 0).all()


def test_a_benefit_below_zero_does_not_raise_a_carers_award():
    """£86.45 a week in 2026/27 is the most there is."""
    carer = {"care_hours": 35, "esa_contrib_reported": -500}
    assert calculate([carer], variable="carers_allowance") == close([86.45 * 52])


def test_a_trading_loss_comes_off_what_is_left():
    """£30,000 less £3,000 is £180, so the £444 that payroll took stands. With
    £3,000 of interest it is 9% of £5,000."""
    borrowers = [
        pay(trading_loss=3_000, savings_interest_income=interest)
        for interest in (1_500, 3_000)
    ]
    assert calculate(borrowers) == close([444, 450])


@pytest.mark.parametrize(
    "plan, threshold, rate",
    [
        ("PLAN_1", 26_900, 0.09),
        ("PLAN_2", 29_385, 0.09),
        ("PLAN_4", 33_795, 0.09),
        ("PLAN_5", 25_000, 0.09),
        ("POSTGRADUATE", 21_000, 0.06),
    ],
)
def test_every_plan_and_nation(plan, threshold, rate):
    borrowers = [
        pay(40_000, dividend_income=dividends, student_loan_plan=plan)
        for dividends in (2_000, 2_001)
    ]
    due = [rate * (40_000 - threshold), rate * (42_001 - threshold)]
    for region in ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"):
        assert calculate(borrowers, region=region) == close(due)


@pytest.mark.parametrize(
    "year, threshold",
    [(2015, 17_335), (2018, 18_330), (2020, 19_390), (2023, 22_015), (2025, 26_065)],
)
def test_earlier_years(year, threshold):
    borrowers = [
        pay(savings_interest_income=interest, student_loan_plan="PLAN_1")
        for interest in (2_000, 2_001)
    ]
    due = [0.09 * (30_000 - threshold), 0.09 * (32_001 - threshold)]
    assert calculate(borrowers, year) == close(due)


def test_each_partner_has_their_own_limit():
    """£1,500 each is left out for both, though they have £3,000 together. A
    lodger in the same home has £2,500."""
    year = 2026
    adults = {"first": 1_500, "second": 1_500, "lodger": 2_500}
    people = {
        name: {
            "age": {year: 35},
            "employment_income": {year: 30_000},
            "dividend_income": {year: dividends},
            "student_loan_plan": {year: "PLAN_5"},
            "files_tax_return": {year: True},
        }
        for name, dividends in adults.items()
    }
    situation = {
        "people": people,
        "benunits": {
            "couple": {"members": ["first", "second"]},
            "lodger family": {"members": ["lodger"]},
        },
        "households": {"home": {"members": list(adults)}},
    }
    result = Simulation(situation=situation).calculate("student_loan_repayment", year)
    assert result == close([450, 450, 675])


def test_nothing_below_nil_or_over_the_balance():
    borrowers = [
        {"dividend_income": 2_000},
        {"dividend_income": 30_000},
        {"dividend_income": 30_000, "student_loan_balance": 100},
        {"dividend_income": 30_000, "student_loan_plan": "NONE"},
    ]
    assert calculate(borrowers) == close([0, 450, 100, 0])


def test_plan_2_interest_reads_the_same_income():
    """Pay at the lower threshold of £29,385 in 2026/27, with RPI set to 3%. The
    rate rises by 3 points over the £23,500 to the higher threshold of £52,885."""
    borrowers = [
        pay(
            29_385,
            savings_interest_income=interest,
            student_loan_plan="PLAN_2",
            in_plan_2_course_period=False,
        )
        for interest in (0, 2_000, 2_000.01, 2_001)
    ]
    borrowers.append(pay(29_385, esa_contrib_reported=5_000))
    reform = {
        "gov.hmrc.student_loans.interest_rates.rpi_to_march": {"2026": 0.03},
    }
    rates = calculate(borrowers, variable="plan_2_interest_rate", reform=reform)
    added = [0, 0, 2_000.01, 2_001, 0]
    expected = [0.03 + 0.03 * amount / 23_500 for amount in added]
    assert rates == pytest.approx(expected, abs=1e-8)


def test_interest_of_500_is_left_out_of_the_2016_plan_2_rate():
    """£23,000 of pay is £2,000 over the lower threshold of £21,000, and the higher
    one is £41,000. RPI was 0.9% for five months and 1.6% for seven."""
    borrower = pay(
        23_000,
        age=30,
        savings_interest_income=500,
        student_loan_plan="PLAN_2",
        in_plan_2_course_period=False,
    )
    rates = calculate([borrower], 2016, variable="student_loan_interest_rate")
    expected = (5 * 0.009 + 7 * 0.016) / 12 + 0.03 * 2_000 / 20_000
    assert expected == pytest.approx(0.01608333, abs=1e-8)
    assert rates == pytest.approx([expected], abs=1e-8)


def test_a_reform_to_the_limit():
    path = "gov.hmrc.student_loans.unearned_income_limit"
    borrowers = [pay(dividend_income=amount) for amount in (500, 501)]
    due = calculate(borrowers, reform={path: {"2026": 500}})
    assert due == close([450, 495.09])
