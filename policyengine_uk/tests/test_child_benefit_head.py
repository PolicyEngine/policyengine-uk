"""ITEPA 2003 ss 681B–C. Only the single recipient owes the charge."""

import pytest

from policyengine_uk.tests.test_child_benefit_separate_awards import SINGLE, families


def test_single_younger_head():
    cases, expected = [], []
    # £27.05 × 52 floors to £1,406. Each complete £200 adds one
    # percentage point. At 49% and 99% floor the product again.
    for pay, charge in [
        (59_999.99, 0),
        (60_000, 0),
        (60_000.01, 0),
        (69_999.99, 688),
        (70_000, 703),
        (70_000.01, 703),
        (79_999.99, 1391),
        (80_000, 1406),
        (80_000.01, 1406),
    ]:
        for order in (1, -1):
            members = [
                (42, 17_000, {"is_benunit_head": {2026: False}}),
                (34, pay, {"is_benunit_head": {2026: True}}),
                (7, 0, {"is_benunit_head": {2026: False}}),
            ]
            cases.append((members[::order], SINGLE))
            expected.extend([0, charge, 0])
            cases.append(([(30, 12_000, {}), (6, 0, {})], {}))
            expected.extend([0, 0])
    assert families(cases).calculate("CB_HITC", 2026) == pytest.approx(
        expected, abs=0.01
    )


def test_single_head_defaults_and_overrides():
    head = {"is_benunit_head": {2026: True}}
    cases = []
    for older, younger in [
        ({}, {}),
        ({}, {"is_benunit_head": {2026: False}}),
        ({"is_claimant_or_partner": {2026: True}}, head),
        ({"child_benefit_reported": {2026: 1406.6000}}, head),
    ]:
        cases.append(([(42, 17_000, older), (34, 80_000, younger), (7, 0, {})], SINGLE))
    assert families(cases).calculate("CB_HITC", 2026) == pytest.approx(
        [0] * 12, abs=0.01
    )
