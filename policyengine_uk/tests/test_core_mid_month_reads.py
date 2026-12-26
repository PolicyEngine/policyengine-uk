"""Reads of a month that starts mid-month, which core answers with the 1st's.

These are strict expected failures for a known core fault (policyengine-core#526),
so they fail once core fixes it. They are kept apart from
test_uc_first_reclaim.py because that file is in core_approval_tests.txt, which
would then reject the core version with the fix.
"""

import pytest

from policyengine_uk.tests.test_uc_first_reclaim import (
    MID_MONTH,
    MIDS,
    OUTPUTS,
    _core_simulation,
)


@pytest.mark.parametrize("method", ["calculate", "calculate_add"])
@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "Core 3.43.0 simulations/simulation.py:2480 reads July's cache key "
        "and line 2986 subdivides sums from the first of July."
    ),
)
def test_core_mid_month_calculation_after_july(method):
    sim = _core_simulation()
    for name in OUTPUTS:
        sim.calculate(name, "2022-07")
    calculate = getattr(sim, method)
    results = [calculate(name, MID_MONTH)[0] for name in OUTPUTS]
    assert results == [False, 0, 0]


@MIDS
@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "Core 3.43.0 simulations/simulation.py:3433 reads the monthly key "
        "from data_storage/in_memory_storage.py:207 without a formula."
    ),
)
def test_core_mid_month_get_array_cannot_return_july(mid):
    assert _core_simulation().get_array("uc_reclaim_earnings", mid) is None
