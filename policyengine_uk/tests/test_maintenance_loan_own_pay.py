"""A student's own pay doesn't count in the income their support is assessed on.

Education (Student Support) Regulations 2011 Sch 4 para 4(1)(a) deducts from the
student's taxable income "any remuneration for work done during any academic year
of the eligible student's course". The words are the same on 1 August of 2016,
2018, 2020, 2022 and 2024 to 2026. The deduction is for the student alone: paras
5 and 6 have none for the pay of their parents or partner. The contribution worked
out from that income reduces the grants too (regs 99, 103 and 104).
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

STUDENT = {"age": 30, "in_HE": True}
PARTNER = {"age": 32, "in_HE": False}
CHILD = {"age": 4, "childcare_expenses": 5_000}


def calculate(names, families, year=2024, region="NORTH_WEST"):
    """The named variables for every person of one home. Each family is a list of
    people. The first person of the first family is the head of the household."""
    people, benunits = {}, {}
    for f, family in enumerate(families):
        members = []
        for n, inputs in enumerate(family):
            person = f"person {f} {n}"
            head = {"is_household_head": f == n == 0}
            people[person] = {k: {year: v} for k, v in {**inputs, **head}.items()}
            members.append(person)
        benunits[f"family {f}"] = {
            "members": members,
            "would_claim_uc": {year: False},
            "would_claim_tfc": {year: False},
        }
    homes = {"home": {"members": list(people), "region": {year: region}}}
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": homes}
    )
    results = [
        np.asarray(simulation.calculate(name, year), dtype=float).round(2).tolist()
        for name in names
    ]
    return results if len(names) > 1 else results[0]


def assessed(*families, **options):
    return calculate(["maintenance_loan_household_income"], families, **options)


@pytest.mark.parametrize("pay", [0, 2_105, 15_000, 60_000])
def test_the_loan_does_not_fall_with_the_students_own_pay(pay):
    """The partner's £25,000 leaves the whole loan of 2024/25, £10,227."""
    couple = [{**STUDENT, "employment_income": pay}]
    couple += [{**PARTNER, "employment_income": 25_000}]
    names = ["maintenance_loan_household_income", "maintenance_loan"]
    income, loan = calculate(names, [couple])
    assert income[0] == 25_000
    assert loan == [10_227, 0]


@pytest.mark.parametrize(
    "partner_pay, loan", [(25_006.83, 10_227), (25_006.84, 10_226)]
)
def test_the_first_step_turns_on_the_partners_pay_alone(partner_pay, loan):
    """Reg 80A(2) takes £1 off for a complete £6.84 above £25,000 in 2024/25."""
    couple = [{**STUDENT, "employment_income": 2_105.45}]
    couple += [{**PARTNER, "employment_income": partner_pay}]
    assert calculate(["maintenance_loan"], [couple])[0] == loan


@pytest.mark.parametrize("year", range(2015, 2031))
def test_every_year(year):
    """The same income as when the student has no pay. From 2029 the model takes
    a little off everyone's pay for the limit on salary sacrifice."""
    working = {**STUDENT, "employment_income": 9_876.54}
    partner = {**PARTNER, "employment_income": 31_234.56}
    income = assessed([working, partner], year=year)[0]
    assert income == assessed([STUDENT, partner], year=year)[0]
    assert income == pytest.approx(31_234.56, rel=0.002)


@pytest.mark.parametrize(
    "other",
    [
        {"savings_interest_income": 3_000},
        {"dividend_income": 3_000},
        {"private_pension_income": 3_000},
        {"property_income": 6_000},
        {"self_employment_income": 6_000},
        {"statutory_sick_pay": 1_200},
        {"benefits_in_kind": 2_500},
    ],
)
def test_the_students_other_income_still_counts(other):
    """The student is assessed on the same income as one who has no pay."""
    without_pay = assessed([{**STUDENT, **other}])
    with_pay = assessed([{**STUDENT, **other, "employment_income": 8_000}])
    assert without_pay[0] > 0
    assert with_pay == without_pay


@pytest.mark.parametrize(
    "inputs, expected",
    [
        ({"employee_pension_contributions": 1_000}, 0),
        ({"personal_pension_contributions": 1_000}, 0),
        ({"employment_expenses": 500, "savings_interest_income": 2_000}, 2_000),
        ({"payroll_giving": 300, "savings_interest_income": 2_000}, 2_000),
        # The loss comes off the pay before it comes off the interest.
        ({"trading_loss": 5_000, "savings_interest_income": 2_000}, 2_000),
        ({"trading_loss": 9_000, "savings_interest_income": 2_000}, 1_000),
        ({"trading_loss": 20_000, "savings_interest_income": 2_000}, 0),
    ],
)
def test_nothing_comes_off_twice(inputs, expected):
    """Never a negative amount that would lower the partner's income."""
    student = {**STUDENT, "employment_income": 8_000, **inputs}
    assert assessed([student])[0] == expected
    couple = [student, {**PARTNER, "employment_income": 25_000}]
    assert assessed(couple)[0] == 25_000 + expected


def test_the_parents_pay_still_counts():
    """A student of 20 at home, first in a family of their own, then listed in
    their parent's."""
    parent = {"age": 48, "in_HE": False, "employment_income": 30_000}
    student = {"age": 20, "in_HE": True}
    working = {**student, "employment_income": 7_000}
    assert assessed([parent], [working]) == [30_000, 30_000]
    assert assessed([parent, working])[1] == assessed([parent, student])[1]


def test_two_students_in_a_couple():
    """Each is assessed on the other's pay, and not on their own."""
    first = {**STUDENT, "employment_income": 8_000}
    second = {**STUDENT, "employment_income": 3_000}
    assert assessed([first, second]) == [3_000, 8_000]


def test_income_entered_for_the_student():
    pay = {**STUDENT, "employment_income": 8_000}
    entered = {**pay, "maintenance_loan_household_income": 31_000}
    assert assessed([entered]) == [31_000]
    # An income entered without any pay is all other income.
    assert assessed([{**STUDENT, "adjusted_net_income": 9_000}]) == [9_000]
    assert assessed([{**pay, "adjusted_net_income": 9_000}]) == [1_000]
    assert assessed([{**pay, "adjusted_net_income": 5_000}]) == [0]


def test_a_person_who_does_not_study_keeps_their_pay_in_the_figure():
    worker = {"age": 30, "in_HE": False, "employment_income": 8_000}
    assert assessed([worker]) == [8_000]


@pytest.mark.parametrize(
    "grant, limit, amount",
    [
        ("adult_dependants_grant", 15_835.98, 3_545),
        ("parents_learning_allowance", 18_957.98, 2_024),
        ("childcare_grant", 20_107.23, 4_250),
    ],
)
def test_the_grants_do_not_count_the_students_pay(grant, limit, amount):
    """Either side of the published limit in 2025/26, by the partner's pay."""
    student = {
        **STUDENT,
        "is_parent": True,
        "childcare_grant_full_time_student": True,
        "employment_income": 9_000,
    }
    for partner_pay, expected in [(limit - 0.01, amount), (limit, 0)]:
        partner = {**PARTNER, "is_parent": True, "employment_income": partner_pay}
        result = calculate([grant], [[student, partner, CHILD]], year=2025)
        assert result[0] == pytest.approx(expected), partner_pay


@pytest.mark.parametrize("evidence", ["in_HE", "travel_grant_abroad_placement"])
def test_the_travel_grant_does_not_count_the_students_pay(evidence):
    """£1,000 of fares less £303. The partner's £39,796 leaves no reduction."""
    student = {
        "age": 30,
        evidence: True,
        "travel_grant_abroad_placement": True,
        "travel_grant_eligible_expenses": 1_000,
        "employment_income": 9_000,
    }
    couple = [student, {**PARTNER, "employment_income": 39_796}]
    assert calculate(["travel_grant"], [couple], year=2025)[0] == 697
