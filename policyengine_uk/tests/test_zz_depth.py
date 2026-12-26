"""Throwaway: does the year work out within a limit on the depth of calls, and where not, which draws."""
import sys
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.zz_carers import carer_homes
from policyengine_uk.tests.zz_homes import odd_homes, situation


@pytest.mark.parametrize("draw, year, limit", [
    *[("carers", 2021, x) for x in (800, 900, 950, 1000, 1200, 1500, 2500)],
    *[("carers", 2019, x) for x in (800, 900, 950, 1000, 1200)],
    *[("odd", 2021, x) for x in (700, 800, 900)],
])
def test_depth(draw, year, limit):
    drawn = carer_homes(500, 1) if draw == "carers" else odd_homes(500, 71)
    f, n = sys._getframe(), 0
    while f: n += 1; f = f.f_back
    sim = Simulation(situation=situation(drawn, year))
    sys.setrecursionlimit(limit + n)
    try:
        sim.calculate("household_net_income", year)
        ok = "FITS"
    except Exception as e:
        ok = f"TOO DEEP {type(e).__name__} {str(e)[:60]!r}" if "ecursion" in str(e) + type(e).__name__ else f"OTHER {type(e).__name__} {str(e)[:200]}"
    finally:
        sys.setrecursionlimit(1000 + n)
    raise AssertionError(f"DEPTH {draw} {year} {limit}: {ok}")
