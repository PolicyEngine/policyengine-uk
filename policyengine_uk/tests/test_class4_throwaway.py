"""Throwaway look at Class 4 balances in projected data."""

import pytest

from policyengine_uk import Microsimulation
from policyengine_uk.tests.test_projection_horizon import _traders

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def test_class_4_balance():
    sim = Microsimulation(dataset=_traders(trading_loss=[5_000.0]))
    got = [float(sim.calculate("ni_class_4_losses_brought_forward", y).iloc[0]) for y in (2025, 2026, 2032)]
    assert got == [5_000, 5_000, 5_000]
