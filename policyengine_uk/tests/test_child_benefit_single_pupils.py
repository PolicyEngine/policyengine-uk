"""The joint charge counts a partner's income, even if still at school."""

import pytest

from policyengine_uk.tests.test_child_benefit_separate_awards import SINGLE, families


@pytest.mark.parametrize("mixed_roles", [False, True])
def test_joint_pupil(mixed_roles):
    cases, expected = [], []
    for age in (18, 19):
        for gap in (14, 15, 16, 20):
            parent = (age + gap, 55_000, {})
            pupil = (
                age,
                10_000,
                {
                    "current_education": {2026: "UPPER_SECONDARY"},
                    "age_started_or_accepted_current_education_or_training": {2026: 17},
                },
            )
            child = (5, 0, {})
            for first, second in ((parent, pupil), (pupil, parent)):
                cases.append(([first, second, child], SINGLE))
                expected.extend([0, 0, 0])
            # 25 complete £200 steps on £65,000. Floor(£1,406 / 4).
            cases.append(([parent, pupil, child], {"relation_type": {2026: "COUPLE"}}))
            expected.extend([351, 0, 0])
            if gap == 14 and age == 18:
                cases.append(([parent, pupil, child], {}))
                expected.extend([351, 0, 0])
    if mixed_roles:
        pair = [
            (a, p, {**facts, "is_claimant_or_partner": {2026: a > 5}})
            for a, p, facts in [parent, pupil, child]
        ]
        cases.append((pair, SINGLE))
        expected.extend([351, 0, 0])
    sim = families(cases, joint=True)
    assert sim.calculate("CB_HITC", 2026) == pytest.approx(expected, abs=0.01)
