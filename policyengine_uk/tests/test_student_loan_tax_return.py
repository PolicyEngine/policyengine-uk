"""Which student loan borrowers are taken to file a tax return (#3696).

SI 2009/470 reg. 28 works out repayments on total income for someone who must send
a return under Taxes Management Act 1970 s. 8. The model takes these to file:

- anyone entered with ``files_tax_return``;
- anyone with trading receipts above the trading allowance, or a trading loss set
  against other income (test_student_loan_repayment_income.py);
- anyone over an amount at which HMRC wants a return, or in a position that needs one
  (Self Assessment Manual SAM100050 and SAM100060, GOV.UK "Who must send a tax
  return" and "Check if you need to send a Self Assessment tax return", Budget 2026,
  and the Employer Bulletins of June 2023 and July 2024), here on each side of each
  amount.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.entities import Person

ENTERED = "files_tax_return"
FILES = "student_loan_repaid_through_tax_return"
REGIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")


def simulate(homes, year, region="LONDON", reform=None):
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
    return Simulation(situation=situation, reform=reform)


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


# One person alone, with an entry for 2025-26 only. In that year: 9% of (£50,000 -
# £28,470) on a return, or what the P60s show. In 2026-27, with none: nothing through
# payroll on £20,000, and 12 x £229 on £60,000.
P60 = "student_loan_payroll_deductions"
PENSIONER = {
    "employment_income": {2025: 20_000, 2026: 20_000},
    "private_pension_income": {2025: 30_000, 2026: 30_000},
}
NEW_JOB = {"employment_income": {2025: 40_000, 2026: 60_000}}
ONE_YEAR = pytest.mark.parametrize(
    "inputs, name, entry, due",
    [
        (PENSIONER, ENTERED, True, (1_937.70, 0)),
        (NEW_JOB, P60, 0, (0, 2_748)),
        (NEW_JOB, P60, 1_032, (1_032, 2_748)),
        (NEW_JOB, P60, 500, (500, 2_748)),
    ],
)


def repaid(simulation, due):
    for year, amount in due.items():
        assert simulation.calculate("student_loan_repayment", year) == close([amount])


@ONE_YEAR
@pytest.mark.parametrize("order", [(2025, 2026), (2026, 2025)], ids=["on", "back"])
def test_an_entry_counts_for_its_own_year_only(inputs, name, entry, due, order):
    person = {
        "student_loan_plan": {2025: "PLAN_2", 2026: "PLAN_2"},
        **inputs,
        name: {2025: entry},
    }
    expected = {year: due[year - 2025] for year in order}
    simulation = simulate([[person]], 2025)
    child = simulation.get_branch("child")
    copy = simulation.clone()
    for each in (child, copy, simulation, simulation.clone()):
        repaid(each, expected)
    # Each year can have its own.
    person[name] = {2025: entry, 2026: {ENTERED: True, P60: 12}[name]}
    both = {2025: due[0], 2026: {ENTERED: 1_855.35, P60: 12}[name]}
    repaid(simulate([[person]], 2025), both)


def one_person(year, inputs, **entry):
    """A made-up dataset for one year."""
    ids = {"person_id": [1], "person_benunit_id": [1], "person_household_id": [1]}
    amounts = {name: [amount[year]] for name, amount in inputs.items()}
    person = {**ids, "age": [38], "student_loan_plan": ["PLAN_2"], **amounts}
    household = {
        "household_id": [1],
        "household_weight": [1.0],
        "region": ["LONDON"],
        "tenure_type": ["OWNED_OUTRIGHT"],
        "rent": [0.0],
        "council_tax": [0.0],
    }
    return UKSingleYearDataset(
        person=pd.DataFrame({**person, **{n: [value] for n, value in entry.items()}}),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(household),
        fiscal_year=year,
    )


@ONE_YEAR
def test_an_entry_in_a_saved_dataset_counts_for_its_own_year(
    inputs, name, entry, due, tmp_path
):
    years = [one_person(2025, inputs, **{name: entry}), one_person(2026, inputs)]
    path = str(tmp_path / "years.h5")
    UKMultiYearDataset(datasets=years).save(path)
    simulation = Simulation(dataset=UKMultiYearDataset(file_path=path))
    for each in (simulation, simulation.clone()):
        repaid(each, dict(zip((2025, 2026), due)))


@ONE_YEAR
def test_a_dataset_for_one_year_gives_later_years_no_entry(inputs, name, entry, due):
    """The model makes the later years from the first. They repay what they would with
    nothing entered for any year."""
    entered = Simulation(dataset=one_person(2025, inputs, **{name: entry}))
    blank = Simulation(dataset=one_person(2025, inputs))
    repaid(entered, {2025: due[0]})
    for year in (2026, 2027):
        amount = blank.calculate("student_loan_repayment", year)[0]
        repaid(entered, {year: amount})
        assert entered.calculate(name, year).tolist() == [
            {ENTERED: False, P60: -1}[name]
        ]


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
        # Together with rent after expenses. Rent alone has to be over £2,500.
        (
            {"property_income": 1_250, "miscellaneous_income": 1_249},
            {"property_income": 1_250, "miscellaneous_income": 1_250},
            1_575,
        ),
        (
            {"property_income": 1_250, "miscellaneous_income": 1_249.99},
            {"property_income": 1_250, "miscellaneous_income": 1_250},
            1_575,
        ),
        (
            {"property_income": 2_500, "miscellaneous_income": 0},
            {"property_income": 2_500, "miscellaneous_income": 1},
            1_575.09,
        ),
        # A loss on rent takes nothing off the tips.
        (
            {"property_income": -500, "miscellaneous_income": 2_499},
            {"property_income": -500, "miscellaneous_income": 2_500},
            1_575,
        ),
        # Interest and dividends have their own amount, so they don't count here.
        (
            {
                "property_income": 1_250,
                "miscellaneous_income": 1_249,
                "savings_interest_income": 9_999,
            },
            {
                "property_income": 1_250,
                "miscellaneous_income": 1_250,
                "savings_interest_income": 9_999,
            },
            2_474.91,
        ),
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
        # Job expenses: more than £2,500. They come off total income.
        (
            {"savings_interest_income": 6_000, "employment_expenses": 2_500},
            {"savings_interest_income": 6_000, "employment_expenses": 2_501},
            1_664.91,
        ),
        (
            {"savings_interest_income": 6_000, "employment_expenses": 2_500},
            {"savings_interest_income": 6_000, "employment_expenses": 2_500.01},
            1_664.9991,
        ),
        # The annual allowance charge: pension input over £60,000.
        (
            {
                "savings_interest_income": 6_000,
                "employer_pension_contributions": 60_000,
                "unused_pension_annual_allowance": 0,
            },
            {
                "savings_interest_income": 6_000,
                "employer_pension_contributions": 60_001,
                "unused_pension_annual_allowance": 0,
            },
            1_890,
        ),
        # A trade's receipts before expenses: more than £1,000. It made no profit.
        (
            {"savings_interest_income": 6_000, "self_employment_gross_receipts": 1_000},
            {"savings_interest_income": 6_000, "self_employment_gross_receipts": 1_001},
            1_890,
        ),
        # Receipts are at least the profit, which capital allowances cover here.
        (
            {
                "savings_interest_income": 6_000,
                "self_employment_income": 1_000,
                "capital_allowances": 1_000,
            },
            {
                "savings_interest_income": 6_000,
                "self_employment_income": 1_001,
                "capital_allowances": 1_001,
            },
            1_890,
        ),
    ],
)
def test_each_side_of_each_amount(under, over, due, region):
    """An entry of no doesn't overrule HMRC's test."""
    people = [borrower(**under), borrower(**over), borrower(**over, **{ENTERED: False})]
    assert alone(people, 2026, FILES, region=region).tolist() == [False, True, True]
    assert alone(people, 2026, region=region) == close([1_344, due, due])


@pytest.mark.parametrize(
    "year, plan, pay, rent, tips, interest, due",
    [
        (2026, "PLAN_5", 40_000, 2_400, 2_400, 0, 1_782),
        (2016, "PLAN_1", 40_000, 1_500, 1_500, 0, 2_295.45),
        (2025, "PLAN_2", 40_000, 2_400, 2_400, 0, 1_469.70),
        (2026, "PLAN_5", 40_000, 1_400, 1_100, 9_000, 2_385),
        (2025, "PLAN_1", 62_000, 2_500, 2_499, 6_000, 4_224.06),
    ],
)
def test_rent_and_tips_are_one_sum(year, plan, pay, rent, tips, interest, due):
    """9% of all the income over the threshold: £25,000, £17,495, £28,470, £25,000 and
    £26,065. Payroll alone would take less."""
    person = borrower(
        pay,
        plan,
        property_income=rent,
        miscellaneous_income=tips,
        savings_interest_income=interest,
    )
    assert alone([person], year) == close([due])


@pytest.mark.parametrize("entry", [{}, {ENTERED: False}], ids=["none", "no"])
def test_job_expenses_and_the_annual_allowance_charge(entry):
    """Plan 1 in 2025-26: 9% of (£57,000 - £26,065), and of (£85,000 - £26,065)."""
    people = [
        borrower(
            40_000,
            "PLAN_1",
            employment_expenses=3_000,
            private_pension_income=20_000,
            **entry,
        ),
        borrower(
            80_000,
            "PLAN_1",
            employer_pension_contributions=65_000,
            savings_interest_income=5_000,
            **entry,
        ),
    ]
    assert alone(people, 2025) == close([2_784.15, 5_304.15])


@pytest.mark.parametrize("year", range(2015, 2031))
def test_job_expenses_are_a_reason_until_2027(year):
    """Budget 2026 removes the £2,500 threshold from 6 April 2028."""
    people = [
        borrower(plan="PLAN_1", employment_expenses=amount)
        for amount in (2_500, 2_501, 9_000)
    ]
    assert alone(people, year, FILES).tolist() == [False, year < 2028, year < 2028]


@pytest.mark.parametrize(
    "year, limit",
    [(2015, 0), (2016, 0), (2017, 1_000), (2026, 1_000), (2027, 3_000)],
)
def test_trading_receipts_over_the_trading_allowance(year, limit):
    """There was no allowance until 2017-18, so any trade needed a return."""
    people = [
        borrower(plan="PLAN_1", self_employment_gross_receipts=receipts)
        for receipts in (limit, limit + 1)
    ]
    assert alone(people, year, FILES).tolist() == [False, True]


@pytest.mark.parametrize("year, due", [(2018, 1_950.30), (2025, 1_704.15)])
def test_off_payroll_workers_file(year, due):
    """HMRC wants a return from them. A managed service company (Chapter 9) is under
    other rules. Plan 1, over £18,330 and £26,065; payroll takes 12 x £125 and
    12 x £104."""
    pay = {2018: 35_000, 2025: 40_000}[year]
    people = [
        borrower(
            pay,
            "PLAN_1",
            savings_interest_income=5_000,
            owned_company_intermediary_earnings_chapter=chapter,
        )
        for chapter in ("NONE", "CHAPTER_8", "CHAPTER_9", "CHAPTER_10")
    ]
    assert alone(people, year, FILES).tolist() == [False, True, False, True]
    payroll = {2018: 1_500, 2025: 1_248}[year]
    assert alone(people, year) == close([payroll, due, payroll, due])


@pytest.mark.parametrize(
    "less, due",
    [
        ({"personal_pension_contributions": 4_000}, 677.70),
        ({"employment_expenses": 2_000}, 857.70),
        ({"trading_loss": 10_000}, 137.70),
    ],
)
def test_a_deemed_employer_takes_no_repayments(less, due):
    """Off-payroll (Chapter 10), the return's figure is the whole repayment: 9% of
    £40,000 less each amount, over £28,470. Where the worker's own company runs payroll
    (Chapter 8), its 12 x £86 stands, as it does for any employee."""
    people = [
        borrower(
            40_000,
            "PLAN_2",
            owned_company_intermediary_earnings_chapter=chapter,
            **less,
        )
        for chapter in ("CHAPTER_10", "CHAPTER_8", "NONE")
    ]
    assert alone(people, 2025) == close([due, 1_032, 1_032])


def test_deductions_entered_from_the_p60():
    """What payroll took stands in place of twelve equal months. Plan 2 in 2025-26, over
    £28,470: a month's share is £2,372.50.

    - Two jobs at £20,000 are each under it, so payroll took nothing. With a £10,000
      trading loss the return's figure is 9% of £1,530.
    - £55,000 from a job and £5,000 of off-payroll work (Chapter 10), with £20,000 of
      personal pension contributions: payroll took 12 x £198, the return's figure is 9%
      of £11,530, and the larger stands. With no entry nothing was taken.
    - £28,000 of pay and a £5,000 bonus in one month: payroll took 9% of (£7,333 -
      £2,372) in that month, £446, and nothing in the others. Equal months give 12 x £33.
    - Someone still on the course has nothing taken: £0 with £40,000 of pay.
    - An amount entered stands up to the balance, and only with a loan.
    """
    two_jobs = borrower(40_000, "PLAN_2", employment_expenses=2_000)
    off_payroll = borrower(
        60_000,
        "PLAN_2",
        personal_pension_contributions=20_000,
        owned_company_intermediary_earnings_chapter="CHAPTER_10",
    )
    low_paid = borrower(28_000, "PLAN_2")
    cases = [
        (borrower(40_000, "PLAN_2", trading_loss=10_000, **{P60: 0}), 137.70),
        (borrower(40_000, "PLAN_2", trading_loss=10_000), 1_032),
        ({**two_jobs, P60: 0}, 0),
        ({**two_jobs, P60: 0, ENTERED: True}, 857.70),
        ({**two_jobs, P60: -1}, 1_032),
        (borrower(33_000, "PLAN_2", **{P60: 446}), 446),
        (borrower(33_000, "PLAN_2"), 396),
        ({**off_payroll, P60: 2_376}, 2_376),
        ({**off_payroll, P60: 1_037}, 1_037.70),
        (off_payroll, 1_037.70),
        ({**low_paid, P60: 500}, 500),
        (low_paid, 0),
        ({**low_paid, P60: 500, "student_loan_balance": 300}, 300),
        ({**low_paid, P60: 500, "student_loan_plan": "NONE"}, 0),
        ({**low_paid, P60: 500, "student_loan_plan": "PLAN_5"}, 0),
    ]
    people, due = zip(*cases)
    assert alone(people, 2025) == close(list(due))


@pytest.mark.parametrize("year", range(2015, 2031))
def test_the_amounts_are_the_same_in_every_year(year):
    """HMRC counts dividends before tax. Until 2015-16 that includes a tax credit
    of one-ninth, so £9,000 paid is £10,000 (SAM100060)."""
    amounts = {
        "property_income": (2_500, 2_501),
        "savings_interest_income": (9_999, 10_000),
        "dividend_income": (8_999, 9_000) if year == 2015 else (9_999, 10_000),
        "miscellaneous_income": (2_499, 2_500),
    }
    people = [
        borrower(plan="PLAN_1", **{name: amount})
        for name, pair in amounts.items()
        for amount in pair
    ]
    people += [
        borrower(plan="PLAN_1", property_income=1_250, miscellaneous_income=tips)
        for tips in (1_249, 1_250)
    ]
    assert alone(people, year, FILES).tolist() == [False, True] * 5


def test_finance_costs_were_an_expense_of_letting_until_2017():
    """£5,000 less £2,500 of mortgage interest is £2,500 in 2016-17. Nothing comes
    off from 2020-21. The same rent counts beside tips."""
    people = [
        borrower(property_income=5_000, property_finance_costs=costs)
        for costs in (2_500, 2_499)
    ]
    assert alone(people, 2016, FILES).tolist() == [False, True]
    assert alone(people, 2020, FILES).all()
    beside_tips = [
        borrower(
            property_income=2_000, property_finance_costs=500, miscellaneous_income=n
        )
        for n in (999, 1_000)
    ]
    assert alone(beside_tips, 2016, FILES).tolist() == [False, True]
    assert alone(beside_tips, 2020, FILES).all()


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


def test_job_expenses_stay_in_the_total_income_test():
    """HMRC measures the £100,000 before tax reliefs. Plan 1 in 2022-23: 12 x £561 on
    £95,000 of pay, and 9% of (£98,001 - £20,195) on a return, after the expenses."""
    people = [
        borrower(
            pay, "PLAN_1", savings_interest_income=5_000, employment_expenses=2_000
        )
        for pay in (95_000, 95_001)
    ]
    assert alone(people, 2022, FILES).tolist() == [False, True]
    assert alone(people, 2022) == close([6_732, 7_002.54])


def test_a_state_pension_above_the_personal_allowance_in_2015():
    """Plan 1, over £17,335: 9% of (£20,000 - £17,335). The allowance was £10,600.
    With pay or a private pension the tax came through PAYE, and from 2016-17 it does
    without them."""
    pensioner = {
        "age": 70,
        "student_loan_plan": "PLAN_1",
        "state_pension": 12_000,
        "savings_interest_income": 8_000,
    }
    people = [
        pensioner,
        {**pensioner, "state_pension": 10_600},
        {**pensioner, "state_pension": 10_601},
        {**pensioner, "employment_income": 500},
        {**pensioner, "private_pension_income": 500},
    ]
    assert alone(people, 2015, FILES).tolist() == [True, False, True, False, False]
    assert alone(people, 2015)[0] == close(239.85)
    assert not alone(people, 2016, FILES).any()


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


@pytest.mark.parametrize(
    "plan, last_free_year, due",
    [
        # 12 x £142 = 9% of a month's share of £40,000 - £21,000.
        ("PLAN_2", 2015, 1_704),
        # 12 x £95 = 6% of the same.
        ("POSTGRADUATE", 2018, 1_140),
    ],
)
def test_nothing_is_due_before_a_plans_first_year(plan, last_free_year, due):
    """SI 2009/470 reg. 15(2C) as it stood in 2015 and in 2018. With job expenses
    of £2,000 or a trade the borrower owed nothing either."""
    person = {"employment_income": 40_000, "employment_expenses": 2_000}
    trader = {"self_employment_income": 40_000}
    for one in (person, trader):
        one = {**one, "student_loan_plan": plan}
        assert alone([one], last_free_year)[0] == 0
        assert alone([one], last_free_year + 1)[0] > 0
    first = alone([{**person, "student_loan_plan": plan}], last_free_year + 1)
    assert first[0] == pytest.approx(due, abs=0.01)


LIMITS = [(2022, 100_000), (2023, 150_000)]


def at_the_limit(limit, expenses, step):
    """Pay, a pension and interest that come to the limit before ``expenses``.
    Interest is under £10,000, which is no reason of its own."""
    interest = 9_000 + step
    pension = 11_000 + 10 * step
    return {
        "employment_income": limit - pension - interest,
        "private_pension_income": pension,
        "savings_interest_income": interest,
        "employment_expenses": expenses,
        "student_loan_plan": "PLAN_2",
    }


@pytest.mark.parametrize("expenses", [0, 500, 500.02])
@pytest.mark.parametrize("year, limit", LIMITS)
def test_whole_pounds_at_the_limit_on_total_income(year, limit, expenses):
    """HMRC wants a return over the limit, not at it."""
    people = [at_the_limit(limit, expenses, step) for step in range(60)]
    assert not alone(people, year, FILES).any()
    people = [at_the_limit(limit + 1, expenses, step) for step in range(60)]
    assert alone(people, year, FILES).all()


@pytest.mark.parametrize("expenses", [0, 500.02])
@pytest.mark.parametrize("pay_share", [0.7, 0.8, 0.95])
@pytest.mark.parametrize("year, limit", LIMITS)
def test_a_penny_over_the_limit_on_total_income(year, limit, pay_share, expenses):
    """Pay with pence loses some of them once expenses come off, or above
    £131,072. A penny over the limit files however the income is split."""
    people = []
    for step in range(100):
        pay = round(pay_share * limit + 0.37 * step, 2)
        interest = round(min(9_000, 0.03 * limit) + 0.11 * step, 2)
        people.append(
            {
                "employment_income": pay,
                "savings_interest_income": interest,
                "private_pension_income": round(limit + 0.01 - pay - interest, 2),
                "employment_expenses": expenses,
                "student_loan_plan": "PLAN_2",
            }
        )
    assert alone(people, year, FILES).all()


@pytest.mark.parametrize(
    "year, region, pay, pension, expenses, due",
    [
        # 9% of (£100,000.01 - £500.02 - £27,295) and of (£150,000.01 - ...).
        (2022, "LONDON", 70_000.12, 29_999.89, 500.02, 6_498.45),
        (2023, "LONDON", 120_000.12, 29_999.89, 500.02, 10_998.45),
        (2023, "WALES", 132_000.24, 17_999.77, 0, 11_043.45),
        # At the limit and a penny under it: twelve deductions from pay.
        (2022, "LONDON", 70_000.12, 29_999.88, 500.02, 3_840),
        (2023, "LONDON", 120_000.12, 29_999.87, 500.02, 8_340),
        # £132,000.23 is stored as the same number as £132,000.24. This borrower is
        # at the limit and owes £9,420, but keeps the result of filing.
        (2023, "WALES", 132_000.23, 17_999.77, 0, 11_043.45),
    ],
)
def test_pay_with_pence_beside_the_limit(year, region, pay, pension, expenses, due):
    person = {
        "employment_income": pay,
        "private_pension_income": pension,
        "employment_expenses": expenses,
        "student_loan_plan": "PLAN_2",
    }
    assert alone([person], year, region=region)[0] == pytest.approx(due, abs=0.015)


def test_the_borrower_a_penny_over_150_000():
    """9% of (£150,000.01 - £27,295), not twelve deductions of £695."""
    person = {
        "employment_income": 120_000,
        "private_pension_income": 20_001.02,
        "savings_interest_income": 9_998.99,
        "student_loan_plan": "PLAN_2",
    }
    assert alone([person], 2023)[0] == pytest.approx(11_043.45, abs=0.01)


@pytest.mark.parametrize("benefit", ["company_car_benefit", "car_fuel_benefit"])
@pytest.mark.parametrize("pension, due", [(14_999, 9_693.37), (14_998.99, 8_340)])
def test_a_benefit_in_kind_beside_pay_with_pence(benefit, pension, due):
    """Pay and the benefit come to £135,001.01, which is stored as £135,001. A penny
    over £150,000 the return has 9% x (£120,000.12 + £14,999 - £27,295), without
    the benefit (reg. 29(4)(e))."""
    person = {
        "employment_income": 120_000.12,
        benefit: 15_000.89,
        "private_pension_income": pension,
        "student_loan_plan": "PLAN_2",
    }
    assert alone([person], 2023)[0] == pytest.approx(due, abs=0.015)


@pytest.mark.parametrize("over", [0, 0.01])
@pytest.mark.parametrize("year, limit", LIMITS)
def test_every_part_of_total_income_counts_to_the_penny(year, limit, over):
    """Amounts under £131,072 are known to the penny, whatever the split."""
    rng = np.random.default_rng(year)
    people = []
    for _ in range(150):
        cents = {
            "company_car_benefit": rng.integers(0, 1_500_000),
            "employment_expenses": rng.integers(0, 200_000),
            "other_investment_income": rng.integers(0, 150_000),
            "savings_interest_income": rng.integers(0, 400_000),
            "dividend_income": rng.integers(0, 400_000),
            "private_pension_income": rng.integers(2_000_000, 5_000_000),
        }
        counted = sum(cents.values()) - cents["employment_expenses"]
        cents["employment_income"] = limit * 100 + round(over * 100) - counted
        people.append(
            {name: int(amount) / 100 for name, amount in cents.items()}
            | {"student_loan_plan": "PLAN_2"}
        )
    assert (alone(people, year, FILES) == (over > 0)).all()


@pytest.mark.parametrize(
    "pension, expenses, due", [(15_999.90, 0, 5_808), (16_000, 500.02, 5_808)]
)
def test_a_scottish_borrower_under_100_000_in_2020(pension, expenses, due):
    """12 x 9% x (£7,000 - £19,390 / 12), in whole pounds: neither has to file."""
    person = {
        "employment_income": 84_000,
        "private_pension_income": pension,
        "employment_expenses": expenses,
        "student_loan_plan": "PLAN_4",
    }
    assert alone([person], 2020, region="SCOTLAND")[0] == due


@pytest.mark.parametrize(
    "person",
    [
        {"employment_income": 40_000, "trade_loss": True},
        {"employment_income": 30_000, "employment_expenses": 2_000},
        {"employment_income": 40_000, "employment_expenses": 2_000},
        {"employment_income": 41_000, "self_employment_income": 6_000},
        {"self_employment_income": 60_000},
    ],
)
def test_nothing_is_due_while_on_the_course(person):
    """SI 2009/470 reg. 15(2): repayments start on the 6 April after the course.
    Only an answer of yes says so, and only for a Plan 2 loan."""
    person = dict(person)
    if person.pop("trade_loss", False):
        person["trading_loss"] = 12_000
    person["student_loan_plan"] = "PLAN_2"
    course = "in_plan_2_course_period"
    people = [
        {**person, course: True},
        {**person, course: False},
        person,
        {**person, course: True, "student_loan_payroll_deductions": 250},
        {**person, course: True, "student_loan_plan": "PLAN_1"},
        {**person, "student_loan_plan": "PLAN_1"},
    ]
    due = alone(people, 2025)
    if "trading_loss" in person:
        assert alone(people, 2025, "student_loan_repaid_through_tax_return").all()
    assert due[0] == 0
    assert due[1] == due[2] > 0
    # What employers took and didn't pay back.
    assert due[3] == 250
    assert due[4] == due[5] > 0


CAR, FUEL = "company_car_benefit", "car_fuel_benefit"


@pytest.mark.parametrize(
    "year, person, at_the_limit, over",
    [
        # 9% x (30,000 + 40,669.38 - 27,295); the benefits don't count. Payroll:
        # 12 x 20.
        (
            2023,
            {
                "student_loan_plan": "PLAN_2",
                "employment_income": 30_000,
                CAR: 70_000.16,
                FUEL: 9_330.47,
                "private_pension_income": 40_669.38,
            },
            240,
            3_903.69,
        ),
        # Pay is under the 19,390 of 2020-21. 9% x (21,704.82 - 19,390).
        (
            2020,
            {
                "student_loan_plan": "PLAN_4",
                "employment_income": 10_000,
                CAR: 70_000.09,
                FUEL: 8_295.10,
                "private_pension_income": 11_704.82,
            },
            0,
            208.33,
        ),
    ],
)
def test_a_car_and_its_fuel_count_to_the_penny(year, person, at_the_limit, over):
    """Each total is a penny over the limit of its year, 150,000 or 100,000. The
    two benefits together lose a penny as a 32-bit number."""
    pension = "private_pension_income"
    under = {**person, pension: person[pension] - 0.01}
    # The two benefits entered as one amount take their place.
    total = {k: v for k, v in person.items() if k not in (CAR, FUEL)}
    total["benefits_in_kind"] = person[CAR] + person[FUEL] - 100
    results = [*alone([person, under], year), *alone([total], year)]
    assert results == pytest.approx([over, at_the_limit, at_the_limit], abs=0.01)


def test_pay_in_two_parts_counts_to_the_penny():
    """Salary sacrifice returned to pay: £67,000.06 is stored as £67,000.0546875.
    The total is £150,000.01 after the pension contribution. 9% x (£67,000.06 +
    £15,999.99 - £1,000.05 - £27,295). A penny less leaves payroll, 12 x £297."""
    person = {
        "student_loan_plan": "PLAN_2",
        "employment_income_before_lsr": 66_000.01,
        "salary_sacrifice_returned_to_income": 1_000.05,
        CAR: 60_000.01,
        FUEL: 8_000,
        "private_pension_income": 15_999.99,
    }
    under = {**person, "private_pension_income": 15_999.98}
    assert alone([person, under], 2023) == pytest.approx([4_923.45, 3_564], abs=0.01)


def test_a_reforms_own_sum_counts_to_the_penny():
    """A reform that makes taxable earnings a plain sum of pay and statutory pay. £66,000.01 of pay and £1,000.05 of
    sick pay are stored together as £67,000.0546875. 9% x (£150,000.01 - £27,295)."""

    class plain_sum(Reform):
        def apply(self):
            class taxable_employment_income(Variable):
                value_type = float
                entity = Person
                label = "Net taxable earnings"
                definition_period = "year"
                adds = ["employment_income", "employment_benefits"]

            self.replace_variable(taxable_employment_income)

    person = {
        "student_loan_plan": "PLAN_2",
        "employment_income": 66_000.01,
        "statutory_sick_pay": 1_000.05,
        "private_pension_income": 82_999.95,
    }
    under = {**person, "private_pension_income": 82_999.94}
    for reform in (None, plain_sum):
        due = alone([person, under], 2023, reform=reform)
        assert due == pytest.approx([11_043.45, 3_564], abs=0.01)


def test_equal_weekly_pay():
    """£803.25 in each of 52 weeks: £23 a week is £1,196 (reg. 44 with a weekly
    earnings period). In twelve equal months it is £1,188, so the P60 settles it."""
    person = {"employment_income": 41_769, "student_loan_plan": "PLAN_2"}
    entered = {**person, "student_loan_payroll_deductions": 1_196}
    assert alone([person, entered], 2025).tolist() == [1_188, 1_196]


@pytest.mark.parametrize(
    "year, threshold",
    [
        (2015, 17_335),
        (2016, 17_495),
        (2017, 17_775),
        (2018, 18_330),
        (2019, 18_935),
        (2020, 19_390),
        (2021, 25_000),
    ],
)
def test_scottish_loans_had_the_plan_1_threshold_until_april_2021(year, threshold):
    """GOV.UK, "Previous annual repayment thresholds". £3,300 a month: in 2020-21
    twelve deductions of 9% x (£3,300 - £19,390 / 12), in whole pounds, are £1,812."""
    person = {
        "employment_income": 39_600,
        "savings_interest_income": 3_000,
        "student_loan_plan": "PLAN_4",
    }
    monthly = int(0.09 * (3_300 - threshold / 12))
    assert alone([person], year, region="SCOTLAND")[0] == 12 * monthly
    if year == 2020:
        assert 12 * monthly == 1_812


@pytest.mark.parametrize(
    "year, payroll, annual", [(2024, 444, 630.90), (2025, 348, 354.15)]
)
@pytest.mark.parametrize("reverse", [False, True])
def test_holiday_let_does_not_decide_filing(year, payroll, annual, reverse):
    # £30,000 pay, £2,000 UK profit. Payroll drops pence each month.
    # A return counts £32,000 in 2024-25 and £30,000 in 2025-26.
    borrower = {
        "age": 35,
        "employment_income": 30_000,
        "student_loan_plan": "PLAN_1",
        "student_loan_balance": 40_000,
        "property_income": 2_000,
        "uk_furnished_holiday_let_profit": 2_000,
    }
    couple = [dict(borrower, files_tax_return=True), borrower]
    expected = [annual, payroll]
    if reverse:
        couple.reverse()
        expected.reverse()
    neighbour = dict(borrower, files_tax_return=False)
    s = simulate([couple, [neighbour]], year)
    assert s.calculate("student_loan_repayment", year) == pytest.approx(
        [*expected, payroll], abs=0.001
    )


def test_uk_holiday_let_profit_is_specific_to_the_tax_year():
    name = "uk_furnished_holiday_let_profit"
    years = (2012, 2013, 2014, 2015, 2023, 2030)
    s = simulate([[{name: dict.fromkeys(years, 2_000)}]], 2023)
    for year in years:
        assert s.calculate(name, year)[0] == 2_000
    assert s.calculate(name, 2024)[0] == 0


@pytest.mark.parametrize(
    "dividend, interest, due",
    [
        # A ninth of a penny under £10,000 with the credit: no return.
        (8_999.99, 0.01, 0),
        (8_999.98, 0.02, 0),
        (8_999.97, 0.03, 0),
        # 9% of £26,000 less £17,335.
        (9_000, 0, 779.85),
        (8_999.99, 0.02, 779.85),
    ],
)
def test_the_dividend_credit_beside_the_limit_in_2015(dividend, interest, due):
    people = [
        {
            "age": 35,
            "employment_income": 16_000,
            "dividend_income": dividend,
            "savings_interest_income": interest,
            "student_loan_plan": "PLAN_1",
            "student_loan_balance": 25_000,
        }
    ]
    assert alone(people, 2015)[0] == close(due)
