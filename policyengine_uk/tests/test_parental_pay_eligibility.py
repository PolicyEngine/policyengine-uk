from policyengine_uk.tests.test_statutory_parental_pay_calculated import (
    SMP,
    SPP,
    alone,
    mother,
    father,
    simulate_as_entered as simulate,
    values,
)
import pytest


@pytest.mark.parametrize("year", [2004, 2010, 2013, 2014, 2015])
@pytest.mark.parametrize("leave", [False, True])
def test_first_payment_year(year, leave):
    employee = {"age": 32, "employment_income": 12000}
    people = [employee]
    if leave:
        people = [
            {**employee, **parent(500), pay + "_qualifying_year": year}
            for pay, parent in [(SMP, mother), (SPP, father)]
        ]
    sim = simulate(year, alone(people))
    expected = [0] * len(people)
    if leave and year == 2015:
        expected = [6 * 450 + 33 * 139.58, 2 * 139.58]
    assert values(sim, "employment_benefits", year) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("payment", [SMP, SPP])
@pytest.mark.parametrize("previous", [False, True])
def test_qualification_must_be_entered_each_year(payment, previous):
    weeks = {2026: 5 if payment == SMP else 1}
    if previous:
        weeks[2025] = 1
    people = []
    for earnings in (128.99, 129):
        person = (
            mother(earnings, first=weeks, later=0)
            if payment == SMP
            else father(earnings, weeks=weeks)
        )
        if previous:
            person[payment + "_qualifying_year"] = {2025: 2025}
        people.append(person)
    sim = simulate(2025, alone(people))
    assert values(sim, payment + "_received", 2026) == pytest.approx([0, 0], abs=0.01)


def test_qualification_is_personal_and_allowance_only_blocks_maternity():
    # £129 at 90% is £116.10. An entered year applies to one person only.
    people = [
        mother(129, 1, 0),
        mother(129, 1, 0, statutory_maternity_pay_qualifying_year=2026),
        mother(
            129,
            1,
            0,
            statutory_maternity_pay_qualifying_year=2026,
            maternity_allowance=0.01,
        ),
        father(
            129,
            1,
            statutory_paternity_pay_qualifying_year=2026,
            maternity_allowance=0.01,
        ),
    ]
    sim = simulate(2026, alone(people))
    assert values(sim, "employment_benefits", 2026) == pytest.approx(
        [0, 116.10, 0, 116.10], abs=0.01
    )


@pytest.mark.parametrize(
    "prior,current,later,expected",
    [
        (7300.02, 7578.48, 33, 7578.48),
        (7300.02, None, 32, 0),
        (187.18, None, 33, 0),
    ],
)
@pytest.mark.parametrize("clear", [False, True])
def test_only_the_current_allowance_precedes_calculated_pay(
    prior, current, later, expected, clear
):
    allowance = {2025: prior}
    if clear or current is not None:
        allowance[2026] = 0 if clear else current
    person = mother(
        500,
        later=later,
        maternity_allowance_reported=allowance,
        statutory_maternity_pay_qualifying_year=2026,
    )
    sim = simulate(2026, alone([person]))
    assert values(sim, "maternity_allowance", 2026) == pytest.approx(
        [0 if clear else expected], abs=0.01
    )
    # Without a current allowance, six weeks at 90% of £500 plus flat weeks.
    pay = 6 * 450 + later * 194.32 if clear or current is None else 0
    assert values(sim, SMP + "_received", 2026) == pytest.approx([pay], abs=0.01)
