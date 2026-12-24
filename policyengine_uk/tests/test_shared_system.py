"""The shared read-only system stays unchanged, and its fingerprint would see
a write."""

from policyengine_uk.tests.shared_system import (
    FINGERPRINT_AT_BUILD,
    READ_ONLY_SYSTEM,
    assert_unchanged,
    fingerprint,
)
from policyengine_uk.tax_benefit_system import system as package_system


def test_shared_system_is_not_the_package_system():
    assert READ_ONLY_SYSTEM is not package_system


def test_shared_system_is_unchanged():
    assert_unchanged()


def test_fingerprint_sees_a_parameter_update():
    copy = READ_ONLY_SYSTEM.clone()
    assert fingerprint(copy) == FINGERPRINT_AT_BUILD
    rate = copy.parameters.get_child("gov.hmrc.income_tax.rates.uk[0].rate")
    rate.update(period="year:2026-01-01:1", value=0.5)
    assert fingerprint(copy) != FINGERPRINT_AT_BUILD


def test_fingerprint_sees_a_neutralised_variable():
    copy = READ_ONLY_SYSTEM.clone()
    copy.neutralize_variable("income_tax")
    assert fingerprint(copy) != FINGERPRINT_AT_BUILD
