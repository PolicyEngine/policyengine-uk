"""Education (Student Support) Regulations 2011, regs 42 and 45–47."""

import pytest

from policyengine_uk.tests.test_grants_for_dependants_income import simulate

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

DEPENDENT = "is_dependent_child_for_student_support"
STUDENT = dict(age=35, is_parent=True, current_education="TERTIARY")
PARTNER = dict(age=36, is_parent=True)
BABY = {"age": 1, DEPENDENT: False}
PLACEMENT = dict(age=4, is_looked_after_by_local_authority=True)
DAUGHTER = dict(STUDENT, age=20, childcare_grant_full_time_student=True)
PARENTS = [dict(age=50, is_parent=True), dict(age=48, is_parent=True)]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "members",
    [
        [dict(age=75), STUDENT, PARTNER, {**PLACEMENT, DEPENDENT: False}],
        [*PARENTS, DAUGHTER, BABY],
        [*PARENTS, DAUGHTER, BABY, dict(age=10, childcare_expenses=5_200)],
        [dict(age=75), STUDENT, PARTNER, PLACEMENT],
        [
            dict(STUDENT, is_claimant_or_partner=True),
            PARTNER,
            {**PLACEMENT, DEPENDENT: False},
        ],
    ],
)
def test_no_qualifying_child(members, reverse):
    family = members[::-1] if reverse else members
    sim = simulate(2026, [(family, dict(would_claim_uc=False), {})])
    # Regs 42 and 46. No child supported by the student, hence no
    # allowance or qualifying charges, even if a sibling has costs.
    assert not sim.calculate(DEPENDENT, 2026).any()
    assert sim.calculate("parents_learning_allowance", 2026).sum() == 0.0000
    assert sim.calculate("childcare_grant", 2026).sum() == 0.0000


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("gap", [14, 15, 16])
def test_inferred_generation(reverse, gap):
    # The younger baby identifies the parent even at a gap of 14.
    members = [
        dict(age=65, is_parent=True),
        dict(age=63, is_parent=True),
        dict(DAUGHTER, age=34),
        BABY,
        dict(age=34 - gap, savings_interest_income=100),
    ]
    sim = simulate(2026, [(members[::-1] if reverse else members, {}, {})])
    # The baby's explicit no leaves all omitted answers at no.
    assert sim.calculate(DEPENDENT, 2026).sum() == 0
    assert sim.calculate("student_support_dependants_income", 2026)[2] == 0.0000
    # Keep the baby outside the count without entering dependency, so
    # the older child's default still tests the age boundary.
    members[3] = dict(age=1, is_looked_after_by_local_authority=True)
    sim = simulate(2026, [(members[::-1] if reverse else members, {}, {})])
    assert sim.calculate(DEPENDENT, 2026).sum() == int(gap >= 15)
    income = sim.calculate("student_support_dependants_income", 2026)
    assert income[2] == (100.0000 if gap >= 15 else 0.0000)


@pytest.mark.parametrize("reverse", [False, True])
def test_young_parent_with_own_baby(reverse):
    members = [*PARENTS, DAUGHTER, dict(age=1)]
    sim = simulate(2026, [(members[::-1] if reverse else members, {}, {})])
    assert sim.calculate(DEPENDENT, 2026)[0 if reverse else -1]
    # Regulation 46 basic amount for one student.
    assert sim.calculate("parents_learning_allowance", 2026).sum() == 2_024.0000


def grant_cases():
    student = dict(STUDENT, childcare_grant_full_time_student=True)
    paid = dict(student, employment_income=600)
    partner = dict(PARTNER, employment_income=19_000)
    own = dict(age=4, childcare_expenses=20_800)
    foster = dict(PLACEMENT, childcare_expenses=20_800)
    low = dict(own, childcare_expenses=5_200)
    yes = {**foster, DEPENDENT: True}
    no = {**foster, DEPENDENT: False}
    # Reg 45: 85% of annual costs, capped at 52 x £199.62 or £342.24.
    # Reg 46: £2,024 per qualifying student before income reductions.
    yield [student, foster], 0.0000, 0.0000
    yield [student, yes], 10_380.2400, 2_024.0000
    # Omitted own child reads as no: no qualifying charges or allowance.
    yield [student, no, own], 0.0000, 0.0000
    yield [student, no, {**own, DEPENDENT: False}], 0.0000, 0.0000
    yield [student, low, foster], 4_420.0000, 2_024.0000
    # Only the placement is answered yes: 52 x £199.62.
    yield [student, yes, own], 10_380.2400, 2_024.0000
    yield [student, student, dict(PLACEMENT, childcare_expenses=5_200)], 0.0000, 0.0000
    # Reg 47: £10,380.24 less (£19,000 - £9,727).
    yield [paid, partner, own], 1_107.2400, 0.0000
    assessed = dict(paid, childcare_grant_assessed_dependants_income=19_000)
    yield [assessed, partner, own], 1_107.2400, 0.0000
    for cost in (12_212.05, 12_212.57):
        yield [student, dict(own, childcare_expenses=cost)], 10_380.2400, 2_024.0000


@pytest.mark.parametrize("members,grant,allowance", list(grant_cases()))
def test_charges_and_assessments(members, grant, allowance):
    sim = simulate(2026, [(members, dict(would_claim_uc=False), {})])
    assert sim.calculate("childcare_grant", 2026).sum() == pytest.approx(
        grant, abs=0.001
    )
    assert sim.calculate("parents_learning_allowance", 2026).sum() == allowance


def test_placement_interest():
    members = [
        STUDENT,
        dict(PARTNER, employment_income=8_000),
        dict(PLACEMENT, savings_interest_income=4_000),
    ]
    sim = simulate(2026, [(members, {}, {})])
    # Reg 47: £8,000 alone is below £8,746, so no reduction.
    assert sim.calculate("adult_dependants_grant", 2026)[0] == 3_545.0000


def test_independent_families():
    student = dict(STUDENT, childcare_grant_full_time_student=True)
    # One placement and one own child in separate families.
    families = [
        ([student, dict(PLACEMENT, childcare_expenses=20_800)], {}, {}),
        ([student, dict(age=4, childcare_expenses=5_200)], {}, {}),
    ]
    sim = simulate(2026, families)
    assert sim.calculate("childcare_grant", 2026).tolist() == [0, 0, 4_420.0000, 0]
    assert sim.calculate("parents_learning_allowance", 2026).tolist() == [
        0,
        0,
        2_024.0000,
        0,
    ]


def test_own_child_controls():
    student = dict(STUDENT, childcare_grant_full_time_student=True)
    families = [
        ([student, dict(age=age, childcare_expenses=5_200)], {}, {})
        for age in range(1, 11)
    ]
    sim = simulate(2026, families)
    # 85% of £5,200 and the basic allowance in all ten families.
    assert sim.calculate("childcare_grant", 2026).tolist() == [4_420.0000, 0] * 10
    allowance = sim.calculate("parents_learning_allowance", 2026)
    assert allowance.tolist() == [2_024.0000, 0] * 10


def test_unclaimed_childcare_with_and_without_an_element():
    student = dict(
        STUDENT, employment_income=600, childcare_grant_full_time_student=True
    )
    child = dict(age=4, childcare_expenses=20_800)
    families = [
        (
            [student, dict(PARTNER, employment_income=pay), child],
            dict(would_claim_uc=False, would_claim_uc_childcare=claim),
            {},
        )
        for pay, claim in [(19_000, False), (600, True)]
    ]
    sim = simulate(2026, families)
    assert sim.calculate("uc_childcare_element", 2026).tolist() == pytest.approx(
        [0.0000, 12_853.0800], abs=0.001
    )
    # Reg 47: £199.62 x 52 less (£19,000 - £9,727) for the first family.
    assert sim.calculate("childcare_grant", 2026)[::3].tolist() == pytest.approx(
        [1_107.2400, 10_380.2400], abs=0.001
    )
