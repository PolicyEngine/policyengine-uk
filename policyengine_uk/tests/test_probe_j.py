import importlib.util
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

spec = importlib.util.spec_from_file_location(
    "pcp", Path(__file__).with_name("test_pension_credit_prescribed_benefits_properties.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
inner = m.test_net_income_does_not_fall_where_guarantee_credit_ends.hypothesis.inner_test


@pytest.mark.parametrize("part", range(8))
def test_search(part):
    @settings(max_examples=150, deadline=None, derandomize=False, database=None, suppress_health_check=list(HealthCheck))
    @given(st.lists(m.family(high=4_000, state_pension=4_000 + 500 * part), min_size=4, max_size=6))
    def go(families):
        inner(families)

    go()
