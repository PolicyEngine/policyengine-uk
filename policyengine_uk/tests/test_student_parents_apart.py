"""SI 2011/1986, Schedule 4 paragraphs 3, 9 and 10 and regulation 103."""

import pytest

from policyengine_uk.tests.test_grants_for_dependants_income import simulate
from policyengine_uk.tests.test_student_contribution_sharing import TRAVEL, students

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def family(case):
    year = 2016 if case == 4 else 2024
    first = dict(age=50, is_parent=True, maintenance_loan_eligible=False)
    second = dict(age=49, is_parent=True, maintenance_loan_eligible=False)
    child = dict(age=8, maintenance_loan_eligible=False)
    student = dict(age=20, maintenance_loan_eligible=True)
    if case in (1, "course"):
        first.update(dividend_income=41_000)
        second.update(employment_income_before_lsr=15_000)
        if case == 1:
            second.update(would_claim_parents_learning_allowance=False)
        else:
            first.update(parents_learning_allowance_course_eligible=True)
            second.update(parents_learning_allowance_course_eligible=False)
    elif case == 2:
        first.update(TRAVEL, dividend_income=50_000)
        second.update(is_parent=False, employment_income_before_lsr=1_130)
    elif case in (3, 4):
        student = None
        if case == 3:
            first.update(dividend_income=61_130)
            second.update(would_claim_parents_learning_allowance=False)
        else:
            first.update(dividend_income=60_000)
            second.update(employment_income_before_lsr=1_130)
    elif case == 5:
        first.update(TRAVEL, dividend_income=54_000)
        student.update(age=21)
    else:
        child = None
        first.update(maintenance_loan_eligible=case == 6)
        second.update(maintenance_loan_eligible=case == 6)
        first.update(TRAVEL, dividend_income=50_000, is_parent=False)
        second.update(TRAVEL, dividend_income=1_130, is_parent=False)
        student.update(maintenance_loan_sponsor_income=48_870)
    return year, first, second, student, child


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "case, expected",
    [
        # £39,870 gives 8 steps. £1,963 - £8.
        (1, 1_955),
        ("course", 1_955),
        # £48,870 gives 1,039 steps, all used by the allowance.
        (2, 1_963 - 1_039 + 7_697),
        # £60,000 gives 2,314 steps shared by two qualifying students.
        (3, 1_963 - 1_157),
        # SI 2011/1986 Schedule 4 paragraphs 9 and 10. £60,000 gives
        # 2,252 steps of £8.97. £1,573 - £2,252 / 2 = £447.
        (4, 1_573 - 2_252 / 2),
        # £52,870 gives 1,497 steps, all used by the allowance.
        (5, 1_963 - 1_497 + 7_697),
        # £50,000 gives 1,168 steps and £1,130 gives none.
        (6, [7_697 - 1_168, 7_697]),
        ("no-loan", [7_697 - 1_168, 7_697]),
    ],
)
def test_student_parents(case, expected, reverse):
    year, first, second, student, child = family(case)
    pair = (second, first) if reverse else (first, second)
    sim = students(year, *pair, student, married=True, child=child)
    travel = sim.calculate("travel_grant", year)
    allowance = sim.calculate("parents_learning_allowance", year)
    if case in (6, "no-loan"):
        assert travel[:2].tolist() == (expected[::-1] if reverse else expected)
    else:
        i = int(reverse)
        assert allowance[i] + travel[i] == expected
        if case in (1, 3):
            assert allowance[1 - i] == 0


def test_travel_uses_only_the_remaining_pounds():
    # £1,963 - (£18,736 - £14,910) / 2 = £50. Only the excess
    # over £50 can absorb the contribution. Travel assesses two steps
    # while the earlier grants assess one.
    cases = []
    for income in (18_736.02, 18_736, 18_735.98, 0):
        parent = dict(
            TRAVEL,
            is_parent=True,
            maintenance_loan_in_higher_education=True,
            maintenance_loan_household_income=39_804.73,
            travel_grant_household_income=39_813.46,
            parents_learning_allowance_household_income=income,
        )
        cases.append(([parent, {"age": 8}], {}, {}))
    sim = simulate(2024, cases)
    assert sim.calculate("parents_learning_allowance", 2024)[::2] == pytest.approx(
        [50, 50, 50, 1_962], abs=0.001
    )
    assert sim.calculate("travel_grant", 2024)[::2] == pytest.approx(
        [7_695, 7_695, 7_695.0100, 7_696], abs=0.001
    )


def test_first_303_pounds():
    cases = [
        ([dict(TRAVEL, travel_grant_eligible_expenses=cost)], {}, {})
        for cost in (302.99, 303, 303.01)
    ]
    assert simulate(2024, cases).calculate("travel_grant", 2024) == pytest.approx(
        [0, 0, 0.0100], abs=0.001
    )


@pytest.mark.parametrize("year,step", [(2016, 897), (2024, 873)])
def test_shared_income_in_whole_pence(year, step):
    cases = []
    expected = []
    for steps in (0, 1, 6_210, 6_211):
        for delta in (-1, 0, 1):
            income = (3_979_600 + steps * step + delta) / 100
            due = min(6_210, max(0, steps - int(delta < 0)))
            for difference in (-0.01, 0, 0.01):
                pair = [
                    dict(
                        age=age,
                        maintenance_loan_in_higher_education=True,
                        maintenance_loan_household_income=value,
                    )
                    for age, value in [(50, income), (49, income + difference)]
                ]
                cases.append((pair, {"is_married": True}, {}))
                # SI 2011/1986 Schedule 4 paragraphs 9 and 10. In both
                # years, halve each assessment up to £6,210 / 2 = £3,105.
                expected.append(due / 2)
    sim = simulate(year, cases)
    assert sim.calculate("student_support_contribution", year)[::2].tolist() == expected


def test_declining_travel_does_not_end_qualification():
    # Paragraph 10 divides £1,168 by two. Only the claimant gets paid.
    partner = dict(
        TRAVEL, maintenance_loan_eligible=False, travel_grant_household_income=50_000
    )
    other = dict(partner, would_claim_travel_grant=False)
    sim = students(2024, partner, other, married=True)
    assert sim.calculate("travel_grant", 2024).tolist() == [7_113, 0]


def test_contribution_reaches_childcare_before_travel():
    # Reg 103. £1,168 less £1,000 of adult grant leaves £168.
    # £100 of care covers £85, leaving £83 for travel.
    parent = dict(
        TRAVEL,
        is_parent=True,
        maintenance_loan_in_higher_education=True,
        maintenance_loan_household_income=50_000,
        adult_dependants_grant_before_contribution=1_000,
        childcare_grant_eligible=True,
        childcare_grant_award_balance=500,
        would_claim_parents_learning_allowance=False,
    )
    child = dict(age=5, childcare_expenses=100, childcare_grant_child_eligible=True)
    sim = simulate(2024, [([parent, child], {}, {})])
    assert sim.calculate("childcare_grant", 2024)[0] == 0
    assert sim.calculate("travel_grant", 2024)[0] == 7_614


@pytest.mark.parametrize("place", ["AWAY_IN_LONDON", "AWAY_OUTSIDE_LONDON"])
def test_lodger_with_parental_income(place):
    year, first, second, lodger, _ = family(6)
    lodger["maintenance_loan_living_arrangement"] = place
    # £50,000 gives 1,168 steps, shared equally when the parents live elsewhere.
    for pair in ((first, second), (second, first)):
        sim = students(year, *pair, lodger, married=True)
        assert sim.calculate("travel_grant", year)[:2].tolist() == [7_113, 7_113]


def test_only_qualifying_parents_share():
    # Compare two families on £60,000. A qualifying non-claimant counts
    # for paragraph 10. An ineligible spouse leaves all 2,314 steps to one.
    cases = []
    for qualifies in (True, False):
        parent = dict(
            is_parent=True,
            maintenance_loan_in_higher_education=True,
            maintenance_loan_eligible=False,
            maintenance_loan_household_income=60_000,
            parents_learning_allowance_course_eligible=True,
        )
        spouse = dict(
            parent,
            age=39,
            would_claim_parents_learning_allowance=False,
            parents_learning_allowance_course_eligible=qualifies,
        )
        cases.append(([parent, spouse, {"age": 8}], {"is_married": True}, {}))
    sim = simulate(2024, cases)
    assert sim.calculate("parents_learning_allowance", 2024).tolist() == [
        806,
        0,
        0,
        50,
        0,
        0,
    ]
