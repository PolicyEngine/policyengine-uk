"""Student Support Regulations 2011, regulations 42, 45 and 46."""

import pytest

from policyengine_uk.tests.test_grants_for_dependants_income import simulate


@pytest.mark.parametrize("reverse", [False, True])
def test_placement_without_dependency(reverse):
    student = dict(
        age=30,
        is_parent=True,
        is_claimant_or_partner=True,
        employment_income=3_600,
        current_education="TERTIARY",
        childcare_grant_full_time_student=True,
    )
    child = dict(age=3, is_claimant_or_partner=False, childcare_expenses=5_200)
    families = []
    for foster in (True, False):
        members = [
            student,
            student,
            dict(child, is_looked_after_by_local_authority=foster),
        ]
        if reverse:
            members.reverse()
        families.append(
            (members, dict(would_claim_uc=True, would_claim_uc_childcare=False), {})
        )
    sim = simulate(2026, families)
    # No qualifying child in the first family. The second receives 85% of
    # £5,200 once and the regulation 46 basic amount for each student.
    for name, amount in (
        ("childcare_grant", 4_420),
        ("parents_learning_allowance", 2 * 2_024),
    ):
        totals = sim.calculate(name, 2026).reshape(2, 3).sum(axis=1)
        assert totals.tolist() == pytest.approx([0, amount], abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
def test_individual_dependency_answers(reverse):
    families = []
    for foster, answer in [(True, True), (False, False), (False, None), (True, None)]:
        child = dict(age=4, is_looked_after_by_local_authority=foster)
        if answer is not None:
            child["is_dependent_child_for_student_support"] = answer
        members = [dict(age=30, is_parent=True), child, dict(age=6)]
        families.append((members[::-1] if reverse else members, {}, {}))
    sim = simulate(2026, families)
    values = sim.calculate("is_dependent_child_for_student_support", 2026)
    rows = values.reshape(4, 3)
    if reverse:
        rows = rows[:, ::-1]
    # Only the first two households entered dependency. Within each of
    # those, the omitted six-year-old reads as no, as on main.
    assert rows.tolist() == [
        [False, True, False],
        [False, False, False],
        [False, True, True],
        [False, False, True],
    ]


def test_unclaimed_uc_does_not_exclude_childcare_grant():
    parent = dict(
        age=30,
        employment_income=3_600,
        is_parent=True,
        current_education="TERTIARY",
        childcare_grant_full_time_student=True,
    )
    members = [parent, parent, dict(age=3, childcare_expenses=5_200)]
    sim = simulate(2026, [(members, dict(would_claim_uc=False), {})])
    assert sim.calculate("uc_childcare_element", 2026)[0] == 4_420
    assert sim.calculate("universal_credit", 2026)[0] == 0
    # Regulation 45(3)(b) requires an award. 85% of £5,200 is £4,420.
    assert sim.calculate("childcare_grant", 2026).sum() == pytest.approx(
        4_420, abs=0.001
    )


@pytest.mark.parametrize("year", range(2015, 2031))
def test_dependency_and_grant_limits(year):
    # Regulation 45(2), (3)(b) and (5). Annual charges spread over 52 weeks.
    student = dict(
        age=30,
        is_parent=True,
        is_claimant_or_partner=True,
        current_education="TERTIARY",
        childcare_grant_full_time_student=True,
        childcare_grant_assessed_dependants_income=-1,
    )
    families, expected = [], []

    def case(cost, award=0, element=0, count=1):
        children = [dict(age=4, childcare_expenses=cost)] + [dict(age=6)] * (count - 1)
        unit = dict(universal_credit=award, uc_childcare_element=element)
        families.append(([student, *children], unit, {}))

    for charge, award, element in [
        (0, 0, 0),
        (0.01, 0, 0),
        (5_200, 0, 0.01),
        (5_200, 0.01, 0),
        (5_200, 0.01, 0.01),
    ]:
        case(charge, award, element)
        # Before 2019 the element alone still rules the grant out.
        excluded = element and (award or year < 2019)
        expected.append(0 if excluded else charge * 0.85)
    caps = [
        (155.24, 266.15),
        (155.24, 266.15),
        (159.59, 273.60),
        (164.70, 282.36),
        (169.31, 290.27),
        (174.22, 298.69),
        (179.62, 307.95),
        (183.75, 315.03),
        (188.90, 323.85),
        (193.62, 331.95),
        (199.62, 342.24),
    ]
    for count, cap in enumerate(caps[min(year, 2025) - 2015], 1):
        for penny in (-0.01, 0, 0.01):
            case((cap + penny) * 52 / 0.85, count=count)
            expected.append(min(cap + penny, cap) * 52)
    sim = simulate(year, families)
    grants = sim.calculate("childcare_grant", year)
    offset = 0
    for (people, _, _), amount in zip(families, expected):
        assert grants[offset] == pytest.approx(
            amount, abs=0.001 if amount < 1 else 0.01
        )
        offset += len(people)

    children = [
        dict(
            age=age,
            is_claimant_or_partner=False,
            childcare_grant_child_has_special_educational_needs=sen,
            is_looked_after_by_local_authority=placed,
        )
        for age, sen, placed in [
            (14, False, False),
            (15, False, False),
            (16, True, False),
            (17, True, False),
            (17, False, True),
            (18, False, True),
        ]
    ]
    sim = simulate(year, [([student, *children], {}, {})])
    dependent = sim.calculate("is_dependent_child_for_student_support", year)
    eligible = sim.calculate("childcare_grant_child_eligible", year)
    assert dependent.tolist() == [False, True, True, True, True, False, True]
    assert eligible.tolist() == [False, True, False, True, False, False, False]
