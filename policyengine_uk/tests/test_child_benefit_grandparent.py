"""ITEPA 2003 ss 681B–C. A partner owes tax only on the couple's award."""

import pytest

from policyengine_uk.tests.test_child_benefit_separate_awards import families


def test_grandparent_and_parent_awards():
    cases, charges, payments = [], [], []
    # Two enhanced awards of £27.05 × 52. Apply complete £200
    # steps above £60,000 to £1,406 and round down again.
    report = {"child_benefit_reported": {2026: 1406.6000}}
    parent = {"is_parent": {2026: True}}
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
        for first, second in [(parent, {}), ({}, {}), (parent, parent)]:
            for order in (1, -1):
                members = [
                    (68, 15_000, report),
                    (35, 22_000, {**report, **first}),
                    (36, pay, second),
                    (7, 0, {}),
                    (1, 0, {}),
                ]
                cases.append((members[::order], {"relation_type": {2026: "COUPLE"}}))
                cases.append(([(30, 12_000, {}), (6, 0, {})], {}))
                charges.extend([0, 0, charge, 0, 0, 0, 0])
                payments.extend([2813.2000, 1406.6000])
    sim = families(cases)
    assert sim.calculate("CB_HITC", 2026) == pytest.approx(charges, abs=0.01)
    assert sim.calculate("child_benefit", 2026) == pytest.approx(payments, abs=0.01)
