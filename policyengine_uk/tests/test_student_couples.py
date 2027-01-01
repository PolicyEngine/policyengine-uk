"""Student Support Regulations 2011, Schedule 4 and regulations 42 and 103."""

import pytest

from policyengine_uk.tests.test_grants_for_dependants_income import simulate
from policyengine_uk.tests.test_student_contribution_sharing import TRAVEL, students

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


@pytest.mark.parametrize("reverse", [False, True])
def test_unequal_parent_assessments(reverse):
    first = dict(age=40, is_parent=True, dividend_income=60_000)
    second = dict(age=38, is_parent=True)
    pair = (second, first) if reverse else (first, second)
    sim = students(2024, *pair, married=True, child={"age": 8})
    # Sch 4 paras 9 and 10. £1,963 - floor((£58,870 - £39,796) / £8.73) / 2.
    assert sim.calculate("parents_learning_allowance", 2024)[int(reverse)] == 871.0000


@pytest.mark.parametrize("reverse", [False, True])
def test_lodger_with_zero_parental_income(reverse):
    first = dict(TRAVEL, age=50, dividend_income=40_000, maintenance_loan_eligible=True)
    second = dict(
        age=49, employment_income_before_lsr=55_000, maintenance_loan_eligible=False
    )
    lodger = dict(
        age=20,
        maintenance_loan_eligible=True,
        maintenance_loan_living_arrangement="AWAY_OUTSIDE_LONDON",
        maintenance_loan_sponsor_income=0,
    )
    pair = (second, first) if reverse else (first, second)
    sim = students(2024, *pair, lodger, married=True)
    # £95,000 reaches the cap. £8,000 - £303 - £6,210.
    assert sim.calculate("travel_grant", 2024)[int(reverse)] == 1_487.0000


@pytest.mark.parametrize("reverse", [False, True])
def test_parent_living_with_grandparents(reverse):
    grandparents = [
        dict(age=60, is_parent=True, employment_income_before_lsr=30_000),
        dict(age=58, is_parent=True, employment_income_before_lsr=20_000),
    ]
    daughter = dict(
        age=30,
        is_parent=True,
        dividend_income=50_000,
        maintenance_loan_in_higher_education=True,
    )
    brother = dict(age=20, maintenance_loan_in_higher_education=True)
    members = grandparents + [daughter, {"age": 5}, brother]
    sim = simulate(
        2024, [(members[::-1] if reverse else members, {}, {}), ([{"age": 35}], {}, {})]
    )
    # Only the grandparents are a couple. £1,963 - 1,039 steps on £48,870.
    assert sim.calculate("parents_learning_allowance", 2024)[2] == 924.0000


STUDENT = dict(is_parent=True, maintenance_loan_in_higher_education=True)
CHILD = dict(is_claimant_or_partner=False)
STUDENT_CHILD = dict(CHILD, age=20, maintenance_loan_in_higher_education=True)
NEIGHBOURS = ([{"age": 35}, {"age": 34}, {"age": 6}], {}, {})


def test_student_child_counts_for_the_earlier_disregard():
    # Regs 42(1)(e) and 47(7), 2017/18: two dependent children of a lone
    # parent give £10,792. £1,617 - (£11,500 - £10,792).
    parent = dict(
        STUDENT, age=45, maintenance_income=11_500, is_claimant_or_partner=True
    )
    members = [parent, STUDENT_CHILD, dict(CHILD, age=10)]
    sim = simulate(2017, [(members, {}, {}), NEIGHBOURS])
    assert sim.calculate("parents_learning_allowance", 2017)[0] == pytest.approx(
        909.0000, abs=0.001
    )

    # 2016/17: one dependent child of a couple gives £8,473, all of the
    # partner's pay. No allowance, as the only child is a student.
    student = dict(
        STUDENT,
        age=50,
        is_claimant_or_partner=True,
        adult_dependants_grant_adult_receives_student_finance=False,
    )
    partner = dict(age=49, employment_income=8_473, is_claimant_or_partner=True)
    sim = simulate(
        2016,
        [([student, partner, STUDENT_CHILD], {"is_married": True}, {}), NEIGHBOURS],
    )
    assert sim.calculate("adult_dependants_grant", 2016)[0] == pytest.approx(
        2_757.0000, abs=0.001
    )
    assert sim.calculate("parents_learning_allowance", 2016)[0] == 0.0000


def test_entered_number_of_children_sets_the_earlier_disregard():
    # Two entered children: £10,700 stays under £10,792. The second family
    # enters nothing: £1,617 - (£10,700 - £9,627).
    parent = dict(
        STUDENT, age=45, maintenance_income=10_700, is_claimant_or_partner=True
    )
    members = [parent, dict(CHILD, age=10)]
    families = []
    for count in (2, None):
        entered = {"parents_learning_allowance_dependent_children": count}
        families.append((members, entered if count else {}, {}))
    together = simulate(2017, families)
    assert together.calculate("parents_learning_allowance", 2017)[::2] == pytest.approx(
        [1_617.0000, 544.0000], abs=0.001
    )
    for count, award in ((2, 1_617.0000), (None, 544.0000)):
        unit = (
            {}
            if count is None
            else {"parents_learning_allowance_dependent_children": count}
        )
        sim = simulate(2017, [(members, unit, {}), NEIGHBOURS])
        assert sim.calculate("parents_learning_allowance", 2017)[0] == pytest.approx(
            award, abs=0.001
        )


@pytest.mark.parametrize("grant", [1, 532, 1_168, 1_807])
def test_entered_childcare_grant_has_used_up_the_contribution(grant):
    # Reg 103(b) and (c): a grant that is still paid leaves none of the
    # £1,168 contribution for the £1,963 allowance.
    parent = dict(
        STUDENT,
        age=40,
        maintenance_loan_household_income=50_000,
        childcare_grant=grant,
        is_claimant_or_partner=True,
    )
    sim = simulate(2024, [([parent, dict(CHILD, age=5)], {}, {}), NEIGHBOURS])
    assert sim.calculate("student_support_contribution", 2024)[0] == 1_168.0000
    assert sim.calculate("parents_learning_allowance", 2024)[0] == 1_963.0000


@pytest.mark.parametrize(
    "child", [dict(age=17), dict(age=20, maintenance_loan_eligible=False)]
)
def test_child_with_only_a_travel_grant_is_an_eligible_student(child):
    parent = dict(
        TRAVEL, **STUDENT, age=50, dividend_income=60_000, is_claimant_or_partner=True
    )
    child = dict(TRAVEL, **CHILD, maintenance_loan_in_higher_education=True, **child)
    sim = simulate(2024, [([parent, child], {}, {}), NEIGHBOURS])
    # Regs 42(1)(c) and 46(1): no allowance for a child who is an eligible
    # student. £8,000 - £303 - floor((£58,870 - £39,796) / £8.73).
    assert sim.calculate("parents_learning_allowance", 2024)[0] == 0.0000
    assert sim.calculate("travel_grant", 2024)[0] == 5_513.0000


def test_student_parents_with_their_student_child_at_the_grandparents():
    grandparents = [dict(age=age, is_claimant_or_partner=True) for age in (75, 73)]
    first = dict(TRAVEL, **STUDENT, **CHILD, age=45, dividend_income=50_000)
    second = dict(STUDENT, **CHILD, age=44)
    for parent in (first, second):
        parent["would_claim_parents_learning_allowance"] = False
    members = [*grandparents, first, second, STUDENT_CHILD]
    sim = simulate(2024, [(members, {}, {}), NEIGHBOURS])
    # Sch 4 para 3(4): assessed without the other parent, so nothing is
    # shared. £8,000 - £303 - floor((£48,870 - £39,796) / £8.73).
    assert sim.calculate("travel_grant", 2024)[2] == 6_658.0000


@pytest.mark.parametrize("beside", [False, True])
def test_declined_travel_in_another_home_changes_nothing(beside):
    declines = dict(
        TRAVEL,
        maintenance_loan_in_higher_education=True,
        maintenance_loan_eligible=False,
        would_claim_travel_grant=False,
    )
    parent = dict(
        TRAVEL,
        age=50,
        dividend_income=50_000,
        maintenance_loan_in_higher_education=True,
        maintenance_loan_eligible=True,
        is_claimant_or_partner=True,
    )
    spouse = dict(age=49, employment_income=55_000, is_claimant_or_partner=True)
    home = ([parent, spouse, dict(declines, **CHILD, age=20)], {"is_married": True}, {})
    other = ([dict(declines, age=30)], {}, {}) if beside else NEIGHBOURS
    sim = simulate(2024, [home, other])
    # £105,000 reaches the cap. £8,000 - £303 - £6,210.
    assert sim.calculate("travel_grant", 2024)[0] == 1_487.0000


def test_bursary_year_abroad_has_no_travel_grant():
    student = dict(
        TRAVEL, age=30, maintenance_loan_in_higher_education=True, dividend_income=5_000
    )
    barred = dict(student, travel_grant_receives_means_tested_nhs_bursary=True)
    sim = simulate(2024, [([barred], {}, {}), ([student], {}, {})])
    # Reg 38(4)(a). Without a bursary: £8,000 - £303.
    assert sim.calculate("travel_grant", 2024).tolist() == [0.0000, 7_697.0000]


@pytest.mark.parametrize("payee", [0, 1])
@pytest.mark.parametrize("nil", [False, True])
def test_one_childcare_grant_takes_up_one_contribution(payee, nil):
    parents = [
        dict(
            STUDENT,
            age=age,
            maintenance_loan_household_income=50_000,
            childcare_grant_full_time_student=True,
            childcare_grant_assessed_dependants_income=0,
            is_claimant_or_partner=True,
        )
        for age in (45, 44)
    ]
    parents[payee]["childcare_grant"] = 1_116
    if nil:
        parents[1 - payee]["childcare_grant"] = 0
    child = dict(CHILD, age=5, childcare_expenses=2_000)
    sim = simulate(2024, [([*parents, child], {"is_married": True}, {}), NEIGHBOURS])
    # Reg 103: £1,168 / 2 each. £2,000 x 85% - £584 is the one grant, and the
    # other parent's £584 reduces their own allowance of £1,963.
    assert sim.calculate("childcare_grant", 2024)[:2].sum() == 1_116.0000
    allowances = sim.calculate("parents_learning_allowance", 2024)[:2]
    assert allowances[payee] == 1_963.0000
    assert allowances[1 - payee] == 1_379.0000


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("nil", [False, True])
@pytest.mark.parametrize(
    "incomes,grant,allowances",
    [
        # The younger parent's £584 is already off £2,000 x 85%.
        ((39_796, 50_000), 1_116, (1_963, 1_963)),
        # The younger parent owes nothing, the older one's £584 remains.
        ((50_000, 39_796), 1_700, (1_379, 1_963)),
    ],
)
def test_entered_childcare_grant_takes_up_its_own_payees_contribution(
    incomes, grant, allowances, nil, reverse
):
    older, younger = [
        dict(
            STUDENT,
            age=age,
            maintenance_loan_household_income=income,
            childcare_grant_full_time_student=True,
            childcare_grant_assessed_dependants_income=0,
            is_claimant_or_partner=True,
        )
        for age, income in zip((45, 44), incomes)
    ]
    younger["childcare_grant"] = grant
    if nil:
        older["childcare_grant"] = 0
    pair = [younger, older] if reverse else [older, younger]
    child = dict(CHILD, age=5, childcare_expenses=2_000)
    sim = simulate(2024, [([*pair, child], {"is_married": True}, {}), NEIGHBOURS])
    # Sch 4 paras 9 and 10: floor((£50,000 - £39,796) / £8.73) / 2 = £584.
    assert sim.calculate("childcare_grant", 2024)[:2].sum() == grant
    result = sim.calculate("parents_learning_allowance", 2024)[:2].tolist()
    assert result == list(allowances[::-1] if reverse else allowances)


def test_entered_childcare_grant_beside_a_parent_who_declines_the_allowance():
    older, younger = [
        dict(
            STUDENT,
            age=age,
            maintenance_loan_household_income=50_000,
            childcare_grant_full_time_student=True,
            childcare_grant_assessed_dependants_income=0,
            is_claimant_or_partner=True,
        )
        for age in (45, 44)
    ]
    older["would_claim_parents_learning_allowance"] = False
    younger["childcare_grant"] = 1_116
    child = dict(CHILD, age=5, childcare_expenses=2_000)
    sim = simulate(
        2024, [([older, younger, child], {"is_married": True}, {}), NEIGHBOURS]
    )
    # The younger parent's £584 came off the grant, so the allowance is whole.
    assert sim.calculate("parents_learning_allowance", 2024)[:2].tolist() == [
        0.0000,
        1_963.0000,
    ]


def test_allowance_entered_as_nil_uses_none_of_the_contribution():
    parent = dict(
        TRAVEL,
        **STUDENT,
        age=40,
        maintenance_loan_household_income=50_000,
        is_claimant_or_partner=True,
    )
    child = dict(CHILD, age=5)
    sim = simulate(
        2024,
        [
            ([dict(parent, parents_learning_allowance=0), child], {}, {}),
            ([parent, child], {}, {}),
        ],
    )
    # Reg 103: £1,168 falls on travel, or on the allowance due.
    assert sim.calculate("travel_grant", 2024)[::2].tolist() == [
        6_529.0000,
        7_697.0000,
    ]


@pytest.mark.parametrize("reverse", [False, True])
def test_student_child_cannot_absorb_contribution(reverse):
    first = dict(TRAVEL, age=50, is_parent=True, dividend_income=50_000)
    second = dict(TRAVEL, age=49, is_parent=True, employment_income_before_lsr=15_000)
    pair = (second, first) if reverse else (first, second)
    child = dict(age=20, maintenance_loan_in_higher_education=True)
    sim = students(2024, *pair, married=True, child=child)
    # Reg 42(1)(c) excludes the only child. Reg 103 leaves £7,697 - £1,039.
    assert sim.calculate("travel_grant", 2024)[int(reverse)] == 6_658.0000
    assert sim.calculate("parents_learning_allowance", 2024)[int(reverse)] == 0.0000
