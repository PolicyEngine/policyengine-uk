import pytest
from policyengine_uk.tests.test_housing_benefit_reported_capital_properties import (
    FULL_AWARD, capital_and_award, parents_and_son)


@pytest.mark.parametrize("entry, want", [(30_000, [25_000, 0]), (40_000, [15_000, FULL_AWARD])])
def test_lifetime_isa_entered_at_its_balance(entry, want):
    sim = parents_and_son(25_000, {"son": entry}, lifetime_isa_balance=40_000)
    assert capital_and_award(sim) == pytest.approx(want, abs=0.005)
