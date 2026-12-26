"""Which student loan borrowers are taken to file a tax return (#3696).

SI 2009/470 reg. 28 works out repayments on total income for someone who must send
a return under Taxes Management Act 1970 s. 8. The model takes these to file:

- anyone entered with ``files_tax_return``;
- anyone with a trading profit above the trading allowance, or a trading loss set
  against other income (test_student_loan_repayment_income.py);
- anyone over an amount at which HMRC wants a return (Self Assessment Manual
  SAM100060, GOV.UK "Who must send a tax return", and the Employer Bulletins of June
  2023 and July 2024), here on each side of each amount.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

ENTERED = "files_tax_return"
FILES = "student_loan_repaid_through_tax_return"
REGIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")


def simulate(homes, year, region="LONDON"):
    """Each home is one family: a list of people, borrowers unless they have an age
    under 18. All homes are in one simulation."""
    people, families, households = {}, {}, {}
    for h, home in enumerate(homes):
        names = [f"person {h} {n}" for n in range(len(home))]
        for name, inputs in zip(names, home):
            people[name] = {
                key: value if isinstance(value, dict) else {year: value}
                for key, value in {"age": 38, **inputs}.items()
            }
        families[f"family {h}"] = {"members": names}
        households[f"home {h}"] = {"members": names, "region": {year: region}}
    situation = {"people": people, "benunits": families, "households": households}
    return Simulation(situation=situation)


def alone(borrowers, year, variable="student_loan_repayment", **options):
    """A result for each borrower. Each lives alone."""
    simulation = simulate([[borrower] for borrower in borrowers], year, **options)
    return np.asarray(simulation.calculate(variable, year), float)


def borrower(pay=40_000, plan="PLAN_5", **inputs):
    return {"employment_income": pay, "student_loan_plan": plan, **inputs}


def close(expected):
    return pytest.approx(expected, abs=0.005)


# What a user enters

# Plan 2 in 2025-26, over £28,470.
LANDLORD = borrower(20_000, "PLAN_2", property_income=60_000)
TRADER = {"self_employment_income": 43_470, "student_loan_plan": "PLAN_2"}


@pytest.mark.parametrize(
    "entered", [{}, {ENTERED: True}], ids=["not entered", "entered"]
)
@pytest.mark.parametrize("together", [True, False], ids=["a couple", "two homes"])
def test_a_landlord_and_a_trader_both_file(together, entered):
    """9% of (£80,000 - £28,470) and of (£43,470 - £28,470), and the trader's
    interest rate for £43,470."""
    pair = [{**LANDLORD, **entered}, TRADER]
    simulation = simulate([pair] if together else [[one] for one in pair], 2025)
    assert simulation.calculate("student_loan_repayment", 2025) == close(
        [4_637.70, 1_350]
    )
    rates = simulation.calculate("plan_2_interest_rate", 2025)
    assert rates[1] == alone([TRADER], 2025, "plan_2_interest_rate")[0]


def test_an_entry_is_for_that_person_alone():
    """Pay of £20,000 and a pension of £30,000: 9% of (£50,000 - £28,470) for the
    one who files, and nothing through payroll for the other. The trader files
    with no entry, and one entered as false still does."""
    pensioner = borrower(20_000, "PLAN_2", private_pension_income=30_000)
    people = [
        {**pensioner, ENTERED: True},
        pensioner,
        {**pensioner, ENTERED: False},
        TRADER,
        {**TRADER, ENTERED: False},
    ]
    due = [1_937.70, 0, 0, 1_350, 1_350]
    assert alone(people, 2025) == close(due)
    for start in range(4):
        couple = simulate([people[start : start + 2]], 2025)
        result = couple.calculate("student_loan_repayment", 2025)
        assert result == close(due[start : start + 2])


def test_an_entry_carries_over_until_another():
    """9% of (£50,000 - £29,385) in 2026-27."""
    pensioner = borrower(20_000, "PLAN_2", private_pension_income=30_000)
    entries = ({2025: True}, {2025: True, 2026: False}, {2025: False})
    people = [{**pensioner, ENTERED: entry} for entry in entries]
    assert alone(people, 2026) == close([1_855.35, 0, 0])


def test_an_entry_with_no_loan_or_no_income_changes_nothing():
    people = [{ENTERED: True}, {ENTERED: True, "student_loan_plan": "PLAN_5"}]
    assert alone([*people, borrower(plan="NONE", **{ENTERED: True})], 2026) == close(
        [0, 0, 0]
    )


# HMRC's amounts. Plan 5 in 2026-27, on £40,000 of pay: £15,000 over the threshold
# is 12 x £112 through payroll, and £1,350 on a return before other income.


@pytest.mark.parametrize("region", REGIONS)
@pytest.mark.parametrize(
    "under, over, due",
    [
        # Rent after expenses: more than £2,500.
        ({"property_income": 2_500}, {"property_income": 2_501}, 1_575.09),
        ({"property_income": 2_500}, {"property_income": 2_500.01}, 1_575.0009),
        # Rent before expenses: more than £10,000. £2,100 is left after them.
        (
            {"property_income": 2_100, "property_rental_income": 10_000},
            {"property_income": 2_100, "property_rental_income": 10_001},
            1_539,
        ),
        # Interest and dividends: £10,000 or more, together.
        (
            {"savings_interest_income": 9_999},
            {"savings_interest_income": 10_000},
            2_250,
        ),
        (
            {"savings_interest_income": 9_999.99},
            {"savings_interest_income": 10_000},
            2_250,
        ),
        ({"dividend_income": 9_999}, {"dividend_income": 10_000}, 2_250),
        (
            {"dividend_income": 5_000, "savings_interest_income": 4_999},
            {"dividend_income": 5_000, "savings_interest_income": 5_000},
            2_250,
        ),
        # Other untaxed income: £2,500 or more.
        ({"miscellaneous_income": 2_499}, {"miscellaneous_income": 2_500}, 1_575),
        # Rent from a lodger: more than the rent-a-room limit of £7,500. The £1
        # over it makes £2,001 with the dividends.
        (
            {"dividend_income": 2_000, "sublet_income": 7_500},
            {"dividend_income": 2_000, "sublet_income": 7_501},
            1_530.09,
        ),
        # Capital gains over the exempt £3,000. Gains are not income.
        (
            {"dividend_income": 5_000, "capital_gains": 3_000},
            {"dividend_income": 5_000, "capital_gains": 3_001},
            1_800,
        ),
    ],
)
def test_each_side_of_each_amount(under, over, due, region):
    people = [borrower(**under), borrower(**over)]
    assert alone(people, 2026, FILES, region=region).tolist() == [False, True]
    assert alone(people, 2026, region=region) == close([1_344, due])


@pytest.mark.parametrize("year", range(2015, 2031))
def test_the_amounts_are_the_same_in_every_year(year):
    amounts = {
        "property_income": (2_500, 2_501),
        "savings_interest_income": (9_999, 10_000),
        "dividend_income": (9_999, 10_000),
        "miscellaneous_income": (2_499, 2_500),
    }
    people = [
        borrower(plan="PLAN_1", **{name: amount})
        for name, pair in amounts.items()
        for amount in pair
    ]
    assert alone(people, year, FILES).tolist() == [False, True] * 4


def test_finance_costs_were_an_expense_of_letting_until_2017():
    """£5,000 less £2,500 of mortgage interest is £2,500 in 2016-17. Nothing comes
    off from 2020-21."""
    people = [
        borrower(property_income=5_000, property_finance_costs=costs)
        for costs in (2_500, 2_499)
    ]
    assert alone(people, 2016, FILES).tolist() == [False, True]
    assert alone(people, 2020, FILES).all()


@pytest.mark.parametrize(
    "year, limit",
    [(2015, 100_000), (2022, 100_000), (2023, 150_000), (2024, None), (2030, None)],
)
def test_total_income_over_100000_until_2022_and_150000_in_2023(year, limit):
    """Pay and a pension. From 2024-25 income taxed through PAYE is no reason."""
    pay = (limit or 1_000_000) - 10_000
    people = [borrower(pay, private_pension_income=n) for n in (10_000, 10_001)]
    assert alone(people, year, FILES).tolist() == [False, limit is not None]


def test_a_pension_with_high_pay():
    """Plan 1 in 2022-23, over £20,195: 9% of £89,805 on £110,000. With £10,001 less
    pension it is payroll's 12 x £598 on £99,999. Employee pension contributions
    come off pay before that test."""
    high = borrower(100_000, "PLAN_1")
    people = [
        {**high, "private_pension_income": 10_000},
        {**high, "employment_income": 99_999},
        {
            **high,
            "private_pension_income": 10_000,
            "employee_pension_contributions": 10_000,
        },
    ]
    assert alone(people, 2022, FILES).tolist() == [True, False, False]
    assert alone(people, 2022) == close([8_082.45, 7_176, 7_176])


CHILD = {"age": 5}


@pytest.mark.parametrize(
    "year, pay, other, filed, due",
    [
        # Plan 1 in 2023-24, over £22,015. The parent has £5,000 of dividends.
        (2023, 55_000, 0, [True, False], [3_418.65, 0]),
        # The partner has more income, so the charge and the return are theirs.
        (2023, 55_000, 70_000, [False, True], [2_964, 4_318.65]),
        # No charge on £50,000.
        (2023, 45_000, 0, [False, False], [2_064, 0]),
        # From 2024-25 the charge can be paid through PAYE. Over £24,990.
        (2024, 75_000, 0, [False, False], [4_500, 0]),
    ],
)
def test_the_child_benefit_charge(year, pay, other, filed, due):
    couple = [
        borrower(pay, "PLAN_1", dividend_income=5_000),
        borrower(other, "PLAN_1"),
    ]
    home = simulate([[*couple, CHILD]], year)
    assert home.calculate(FILES, year).tolist()[:2] == filed
    assert home.calculate("student_loan_repayment", year)[:2] == close(due)
    childless = simulate([couple], year)
    assert not childless.calculate(FILES, year).any()


def test_pensions_and_benefits_are_no_reason():
    """HMRC collects tax on them through PAYE codes, or after the year."""
    people = [
        borrower(private_pension_income=50_000),
        borrower(state_pension=11_000, age=70),
        borrower(carers_allowance=4_000),
        borrower(jsa_contrib_reported=3_000),
        borrower(esa_contrib_reported=6_000),
    ]
    assert not alone(people, 2026, FILES).any()
    assert alone(people, 2026) == close([1_344] * 5)
