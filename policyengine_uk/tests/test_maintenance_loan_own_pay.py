"""A student's own pay doesn't count in the income their support is assessed on.

Education (Student Support) Regulations 2011 Sch 4 para 4(1)(a) deducts from the
student's taxable income "any remuneration for work done during any academic year
of the eligible student's course". The words are the same on 1 August of every
year from 2015 to 2026. The deduction is for the student alone: paras
5 and 6 have none for the pay of their parents or partner. The contribution worked
out from that income reduces the travel grant too (regs 99, 103 and 104).

Losses don't come off any income that counts (para 1(1)(o)(i)), so leaving out
the pay can't bring a loss into the open.

Only Childcare Grant still counts the student's pay in its income test.
Regulation 47 reduces the other two grants on dependants' income alone.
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
        # By law no loss comes off: £10,000 less the pay of £8,000.
        ({"trading_loss": 5_000, "savings_interest_income": 2_000}, 2_000),
        ({"trading_loss": 9_000, "savings_interest_income": 2_000}, 2_000),
        ({"trading_loss": 20_000, "savings_interest_income": 2_000}, 2_000),
        # Net pay contributions come out of the pay, others off the interest.
        (
            {"employee_pension_contributions": 900, "savings_interest_income": 2_000},
            2_000,
        ),
        (
            {"personal_pension_contributions": 900, "savings_interest_income": 2_000},
            1_100,
        ),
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


# A loss of £10,000 of this year, and one of an earlier year. By law neither comes
# off (Sch 4 para 1(1)(o)(i), and ITA 2007 s. 23 Step 2 with ss. 64 and 83).
THIS_YEARS_LOSS = {"employment_income": 45_000, "trading_loss": 10_000}
EARLIER_LOSS = {"self_employment_income": 45_000, "loss_relief": 10_000}


@pytest.mark.parametrize("partner", [THIS_YEARS_LOSS, EARLIER_LOSS])
@pytest.mark.parametrize("pay", [0, 8_000, 9_999, 10_000, 10_001, 12_000, 40_000])
def test_a_partners_loss_does_not_come_off(partner, pay):
    """£45,000 whatever the pay: £10,227 less 2,923 complete steps of £6.84."""
    couple = [{**STUDENT, "employment_income": pay}, {**PARTNER, **partner}]
    names = ["maintenance_loan_household_income", "maintenance_loan"]
    income, loan = calculate(names, [couple])
    assert income[0] == 45_000
    assert loan[0] == 7_304


@pytest.mark.parametrize("pay", [0, 8_000, 12_000])
def test_a_parents_loss_does_not_come_off(pay):
    parent = {"age": 48, "in_HE": False, **THIS_YEARS_LOSS}
    student = {"age": 20, "in_HE": True, "employment_income": pay}
    assert assessed([parent], [student])[1] == 45_000
    # Once, too, when the student is listed in the parent's family.
    assert assessed([parent, student])[1] == 45_000
    # An entered sponsor's income is used as it is.
    student["maintenance_loan_sponsor_income"] = 30_000
    assert assessed([parent], [student])[1] == 30_000


def test_only_the_part_of_a_loss_that_is_used_goes_back():
    """The loss brought forward is larger than the profits it can come off."""
    losses = {"capital_allowances": 5_000, "loss_relief": 60_000}
    partner = {**PARTNER, "self_employment_income": 35_000, **losses}
    couple = [{**STUDENT, "employment_income": 40_000}, partner]
    assert assessed(couple)[0] == 30_000


@pytest.mark.parametrize("pay", [0, 8_000, 15_000])
def test_the_students_own_earlier_loss_does_not_come_off(pay):
    """By law the student's £10,000 of profits count, and the partner's £30,000."""
    trade = {"self_employment_income": 10_000, "loss_relief": 10_000}
    student = {**STUDENT, **trade, "employment_income": pay}
    couple = [student, {**PARTNER, "employment_income": 30_000}]
    assert assessed(couple)[0] == 40_000


def test_a_second_familys_loss_changes_nothing():
    """The law doesn't count a housemate's income, so nor does it their loss."""
    housemate = {"age": 32, "in_HE": False, **THIS_YEARS_LOSS}
    student = {**STUDENT, "employment_income": 8_000}
    assert assessed([student], [housemate])[0] == 0


def test_two_students_in_a_couple():
    """Each is assessed on the other's pay, and not on their own. £1,130 comes
    off for a partner who holds an award (paras 6(1) and 5(2)(c))."""
    first = {**STUDENT, "employment_income": 8_000}
    second = {**STUDENT, "employment_income": 3_000}
    assert assessed([first, second]) == [1_870, 6_870]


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


GRANTS = ["adult_dependants_grant", "parents_learning_allowance", "childcare_grant"]
GRANT_INCOMES = [f"{grant}_household_income" for grant in GRANTS]


def grant_couple(student_income, partner_income, children):
    """A student of 30 who can claim all three grants, and a partner of 32."""
    parent = {"is_parent": bool(children)}
    student = {**STUDENT, **parent, "childcare_grant_full_time_student": True}
    partner = {**PARTNER, **parent, **partner_income}
    return [{**student, **student_income}, partner, *children]


@pytest.mark.parametrize(
    "grant, partner_income, children, expected",
    [
        # By law (reg 47) £3,545, £2,918, £1,668 and £418.
        ("adult_dependants_grant", {"employment_income": 8_000}, [], 3_545),
        ("adult_dependants_grant", {"employment_income": 10_000}, [], 2_918),
        ("adult_dependants_grant", {"employment_income": 12_500}, [], 1_668),
        ("adult_dependants_grant", {"employment_income": 15_000}, [], 418),
        # By law £229.
        ("parents_learning_allowance", {"employment_income": 18_500}, [CHILD], 229),
        # By law £1,107.24.
        ("childcare_grant", {"private_pension_income": 19_000}, [CHILD], 0),
    ],
)
def test_only_childcare_grant_still_counts_pay(
    grant, partner_income, children, expected
):
    """In 2025/26 deduct half the excess over £8,746 or £14,910 (reg 47)."""
    couple = grant_couple({"employment_income": 8_000}, partner_income, children)
    assert calculate([grant], [couple], year=2025)[0] == pytest.approx(
        expected, abs=0.01
    )


@pytest.mark.parametrize(
    "grant, limit, amount",
    [
        ("adult_dependants_grant", 15_835.98, 3_545),
        ("parents_learning_allowance", 18_957.98, 2_024),
        ("childcare_grant", 20_107.23, 4_250),
    ],
)
@pytest.mark.parametrize("pay", [0, 9_000])
def test_either_side_of_the_three_grants_limits(grant, limit, amount, pay):
    """The couple's income in 2025/26, with the student's pay or without any."""
    # With £9,000 of pay the partner alone is below both taper thresholds.
    # Childcare Grant without the student's pay, a penny below the limit:
    # £10,380.24 - (£20,107.22 - £9,727) (reg 47(2A)). Main's cutoff ends it.
    awards = (amount if pay else 0.02, 0, 0)
    if grant != "childcare_grant":
        awards = (
            (amount,) * 3
            if pay
            else (
                (0.015, 0.01, 0) if grant == "adult_dependants_grant" else (50, 50, 0)
            )
        )
    for total, expected in zip((limit - 0.01, limit, limit + 0.01), awards):
        partner = {"private_pension_income": round(total - pay, 2)}
        couple = grant_couple({"employment_income": pay}, partner, [CHILD])
        result = calculate([grant], [couple], year=2025)
        assert result[0] == pytest.approx(expected, abs=0.01), total


def test_only_childcare_tests_the_entered_loan_income():
    """The dependants have no income and £15,000 brings no contribution."""
    entered = {"employment_income": 8_000, "maintenance_loan_household_income": 15_000}
    couple = grant_couple(entered, {"employment_income": 0}, [CHILD])
    results = calculate(GRANT_INCOMES + GRANTS, [couple], year=2025)
    assert [r[0] for r in results] == pytest.approx(
        [0, 0, 15_000, 3_545, 2_024, 4_250], abs=0.01
    )


def test_the_three_grants_with_a_student_in_the_parents_family():
    """Parents and own pay are outside reg 47. Childcare keeps its estimate."""
    parent = {"age": 48, "in_HE": False, "employment_income": 30_000}
    student = {"age": 19, "in_HE": True, "employment_income": 7_000}
    names = ["maintenance_loan_household_income", *GRANT_INCOMES]
    family = calculate(names, [[parent, student]])
    assert [r[1] for r in family] == pytest.approx([30_000, 0, 0, 74_000], abs=0.01)
    apart = calculate(names, [[parent], [student]])
    assert [r[1] for r in apart] == pytest.approx([30_000, 0, 0, 37_000], abs=0.01)
    student["maintenance_loan_sponsor_income"] = 20_000
    entered = calculate(names, [[parent, student]])
    assert [r[1] for r in entered] == pytest.approx([20_000, 0, 0, 57_000], abs=0.01)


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


@pytest.mark.parametrize("pay", [0, 45_000])
def test_a_parent_of_60_entered_as_the_students_home(pay):
    """2025/26. £45,000 is 2,980 complete steps of £6.71 over £25,000. £3,000 of
    fares less £303 and 596 complete £8.73 steps on £5,204 leaves £2,101."""
    parent = {"age": 60, "in_HE": False, "employment_income": 45_000}
    student = {
        "age": 20,
        "in_HE": True,
        "employment_income": pay,
        "maintenance_loan_living_arrangement": "LIVING_WITH_PARENTS",
        "travel_grant_abroad_placement": True,
        "travel_grant_eligible_expenses": 3_000,
    }
    names = ["maintenance_loan", "travel_grant"]
    loan, travel = calculate(names, [[parent], [student]], year=2025)
    assert loan[1] == 8_877 - 2_980
    assert travel[1] == pytest.approx(2_101, abs=0.01)
