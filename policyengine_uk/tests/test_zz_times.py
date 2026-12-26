"""Throwaway timings."""

import gc
import subprocess
import sys
import time

import pytest

from policyengine_uk.tests import test_uc_carer_element_order as t
from policyengine_uk.utils import couple_carer_award as c


def test_times(monkeypatch):
    out = []
    t.simulated(t.drawn_couples(5, 5), 2026).calculate(t.NET, 2026)
    real = c.elect_carer
    module_total = c._better_of_both
    for n in (1, 600):
        for year in (2026, 2018):
            for label in ("trial", "no trial", "trial, no gc"):
                monkeypatch.setattr(c, "_better_of_both", module_total if label != "no trial" else lambda person, period, first, choosing: first)
                gc.collect()
                (gc.disable if "gc" in label else gc.enable)()
                a = time.time()
                s = t.simulated(t.drawn_couples(3, n), year)
                b = time.time()
                s.calculate(c.ELECTION, year)
                d = time.time()
                s.calculate(t.NET, year)
                e = time.time()
                out.append(f"{n} {year} {label}: build {b - a:.2f} elect {d - b:.2f} rest {e - d:.2f}")
    gc.enable()
    pytest.fail("\n".join(out))
