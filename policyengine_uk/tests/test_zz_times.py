"""Throwaway timings."""

import time
import traceback

import pytest

from policyengine_uk.tests import test_uc_carer_element_order as t
from policyengine_uk.utils import couple_carer_award as c


def test_times(monkeypatch):
    out, stacks = [], []
    t.simulated(t.drawn_couples(5, 5), 2026).calculate(t.NET, 2026)
    real = c._better_of_both

    def better(person, period, *a):
        if len(stacks) < 2 and str(period) != "2026":
            stacks.append(str(period))
            for f in traceback.extract_stack():
                if "policyengine" in f.filename and "_pytest" not in f.filename and f.name not in ("calculate", "__call__", "_calculate", "_run_formula"):
                    stacks.append(f"{f.filename.split('/')[-1]}:{f.lineno} {f.name}")
        return real(person, period, *a)

    monkeypatch.setattr(c, "_better_of_both", better)
    start = time.time()
    s = t.simulated(t.drawn_couples(5, 200), 2026)
    out.append(f"build {time.time() - start:.2f}")
    start = time.time()
    s.calculate(c.ELECTION, 2026)
    mid = time.time()
    s.calculate(t.NET, 2026)
    out.append(f"elect {mid - start:.2f} rest {time.time() - mid:.2f}")
    pytest.fail("\n".join(out + stacks[:70]))
