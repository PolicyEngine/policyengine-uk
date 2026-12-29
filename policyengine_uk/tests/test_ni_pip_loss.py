"""Part 3 of SR 2016/250. All dates below fall in 2025–26."""

import pytest

from policyengine_uk.tests.test_ni_disability_mitigation import PAYMENT, home


def payment(dla, pip, weeks):
    return home(dla=dla, pip=pip, weeks=weeks).calculate(PAYMENT, 2025)[0]


@pytest.mark.parametrize(
    "dla, pip, expected",
    [
        (89.99, 80, 0),
        (89.995, 80, 0),
        (89.996, 80, 0),
        (90, 80.004, 0),
        (90, 80, 30),
        (90.01, 80, 30),
        (68.10, 58.10, 30),
        (90.015, 80, 30.04),
    ],
)
def test_unrounded_loss(dla, pip, expected):
    # Regulations 8 and 10: test the loss, then truncate 75% weekly.
    assert payment(dla, pip, 4) == pytest.approx(expected)


def test_increase_after_decision():
    # Reg 12(3): four weeks at £118.68, then 44 at £35.88.
    original = payment(187.45, 29.20, 4)
    revised = payment(187.45, 139.60, 44)
    assert original == pytest.approx(474.72)
    assert revised == pytest.approx(1578.72)
    assert original + revised == pytest.approx(2053.44)


def test_entitlement_ends_after_four_weeks():
    # Reg 12(2): PIP ends or the remaining loss is below £10.
    assert payment(187.45, 29.20, 4) == pytest.approx(474.72)


def test_transition_loss_below_threshold():
    # Reg 8: £38.20 at transition vs £29.20 PIP fails, even though
    # the award immediately before termination was £187.45.
    assert payment(187.45, 29.20, 0) == 0


def test_transition_loss_meets_threshold():
    # £39.20 at transition qualifies. Reg 10 uses £187.45 at termination.
    assert payment(187.45, 29.20, 48) == pytest.approx(5696.64)


def test_excluded_periods():
    # Eight qualifying weeks at £45 after excluding 44 weeks.
    assert payment(140, 80, 8) == 360


def test_appeal_payments_used_entire_year():
    assert payment(140, 80, 0) == 0
