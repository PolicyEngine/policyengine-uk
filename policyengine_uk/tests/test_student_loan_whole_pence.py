"""Payroll and Self Assessment under SI 2009/470, regulations 29 and 44."""

from random import Random

import pytest
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

from policyengine_uk.entities import Person
from policyengine_uk.tests.test_student_loan_tax_return import alone, borrower


def test_thousand_splits_of_69000():
    # 6% of (£5,750 - £1,750) is exactly £240 each month.
    rng = Random(3808)
    people = []
    for sick in rng.sample(range(1, 100_001), 1_000):
        maternity = rng.randrange(1, 500_001)
        people.append(
            borrower(
                (6_900_000 - sick - maternity) / 100,
                "POSTGRADUATE",
                statutory_sick_pay=sick / 100,
                statutory_maternity_pay=maternity / 100,
            )
        )
    assert alone(people, 2025) == pytest.approx([2_880] * 1_000, abs=0.01)


def test_two_and_three_parts_either_side_of_a_monthly_step():
    # In 2026, £40,000 over the threshold is £300 a month at 9%,
    # £200 at 6%. A penny less in the year costs one pound less each month.
    people, due = [], []
    for plan, threshold in [
        ("PLAN_1", 26_900),
        ("PLAN_2", 29_385),
        ("PLAN_4", 33_795),
        ("PLAN_5", 25_000),
        ("POSTGRADUATE", 21_000),
    ]:
        monthly = 200 if plan == "POSTGRADUATE" else 300
        for sick in (0, 1_000):
            for penny in (-1, 0, 1):
                people.append(
                    borrower(
                        threshold + 40_000 - sick - 3_000.01 + penny / 100,
                        plan,
                        statutory_sick_pay=sick,
                        statutory_maternity_pay=3_000.01,
                    )
                )
                due.append(12 * (monthly - (penny < 0)))
    assert alone(people, 2026) == pytest.approx(due, abs=0.01)


def test_pay_entered_for_twelve_months():
    person = borrower(
        {"month:2025-01:12": 64_999.99},
        "POSTGRADUATE",
        statutory_sick_pay=1_000,
        statutory_maternity_pay=3_000.01,
    )
    assert alone([person], 2025) == pytest.approx([2_880], abs=0.01)


@pytest.mark.parametrize("condition", [None, "employment_income"])
def test_reformed_earnings_on_a_return(condition):
    class earnings(Reform):
        def apply(self):
            class taxable_employment_income(Variable):
                value_type = float
                entity = Person
                label = "Net taxable earnings"
                definition_period = "year"
                adds = ["employment_income", "employment_benefits"]
                defined_for = condition

            self.replace_variable(taxable_employment_income)

    # Reg 29. With no wages the condition excludes sick pay from the return.
    person = borrower(
        0,
        "PLAN_2",
        statutory_sick_pay=2_000,
        private_pension_income=149_000,
        files_tax_return=True,
    )
    income = 149_000 if condition else 151_000
    assert alone([person], 2023, reform=earnings) == pytest.approx(
        [0.09 * (income - 27_295)], abs=0.01
    )


def test_only_an_eligible_borrowers_statutory_pay_triggers_filing():
    class restricted_benefits(Reform):
        def apply(self):
            class employment_benefits(Variable):
                defined_for = "is_apprentice"

            self.update_variable(employment_benefits)

    # Only the second borrower has income over £150,000 in 2023.
    # The first has no payroll deduction on £2,000 and no return.
    people = [
        borrower(
            0,
            "PLAN_2",
            statutory_sick_pay=2_000,
            private_pension_income=149_000,
            is_apprentice=eligible,
        )
        for eligible in (False, True)
    ]
    assert alone(people, 2023, reform=restricted_benefits) == pytest.approx(
        [0, 0.09 * (151_000 - 27_295)], abs=0.01
    )


def test_a_penny_short_of_69000():
    # £65,999.95 + £1,000.02 + £2,000.02 leaves the deduction just below £240.
    person = borrower(
        65_999.95,
        "POSTGRADUATE",
        statutory_sick_pay=1_000.02,
        statutory_maternity_pay=2_000.02,
    )
    assert alone([person], 2025) == pytest.approx([12 * 239], abs=0.01)


def test_month_entries_keep_the_equal_months_assumption():
    # A single payment in January. The annual model still averages the pay.
    wages = {
        f"2025-{month:02}": 64_999.99 if month == 1 else 0 for month in range(1, 13)
    }
    person = borrower(
        wages,
        "POSTGRADUATE",
        statutory_sick_pay=1_000,
        statutory_maternity_pay=3_000.01,
    )
    assert alone([person], 2025) == pytest.approx([2_880], abs=0.01)


def test_entered_class_1_total_takes_precedence():
    # The supplied £25,400 gives 9% of £400 over the Plan 5 threshold.
    person = borrower(40_000, statutory_sick_pay=800, ni_class_1_income=25_400)
    assert alone([person], 2026) == pytest.approx([36], abs=0.01)
