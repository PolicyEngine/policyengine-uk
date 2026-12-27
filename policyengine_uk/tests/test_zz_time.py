"""Throwaway: how long one reform calculation takes."""
import sys, time
import pytest
from policyengine_uk.tests.test_zz_deep_q3 import CUT, Y, build


def test_time():
    sys.setrecursionlimit(4000)
    out = []
    for k in range(3):
        for tag, reform in (("plain", None), ("cut", CUT)):
            for name in ("universal_credit", "gov_balance"):
                sim = build(reform)
                t = time.time()
                sim.calculate(name, Y)
                out.append(f"{tag} {name} {time.time() - t:.1f}")
    pytest.fail("TIME|" + "|".join(out), pytrace=False)
