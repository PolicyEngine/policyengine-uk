"""Throwaway: the same homes at Python's own limit, with nothing measured."""
import time
import pytest
from policyengine_uk.tests.test_zz_deep_q3 import CUT, RATE, Y, build


@pytest.mark.parametrize("variable", ["gov_balance", "tv_licence"])
def test_plain(variable):
    t = time.time()
    try:
        out = [round(float(x), 2) for x in build(CUT).calculate(variable, Y)]
    except Exception as e:
        out = f"ERROR {type(e).__name__} {str(e)[:90]}"
    pytest.fail(f"PLAIN|{variable}|{time.time() - t:.0f}s|{out}", pytrace=False)
