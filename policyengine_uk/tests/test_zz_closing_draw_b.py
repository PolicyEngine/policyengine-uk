"""Throwaway comparison, not for merging."""
import pytest
from policyengine_uk.tests.test_zz_closing_draw import comp, report
@pytest.mark.parametrize("year", range(2023,2031))
def test_drawn(year):
    report(year, *comp((year,), "closing two"))
