"""Throwaway timings."""

import time
import traceback

import pytest

from policyengine_uk.tests import test_uc_carer_element_order as t
from policyengine_uk.utils import couple_carer_award as c


def test_times(monkeypatch):
    out, elections = [], []
    t.simulated(t.drawn_couples(5, 5), 2026).calculate(t.NET, 2026)
    real = c._better_of_both

    def better(person, period, *a):
        start = time.time()
        result = real(person, period, *a)
        who = [f"{f.filename.split('/')[-1][:-3]}:{f.lineno}" for f in traceback.extract_stack() if "/variables/" in f.filename or "/utils/" in f.filename]
        elections.append(f"{period} {time.time() - start:.1f} {' > '.join(who[-14:])}")
        return result

    monkeypatch.setattr(c, "_better_of_both", better)
    for year in (2026, 2018):
        s = t.simulated(t.drawn_couples(5, 200), year)
        start = time.time()
        s.calculate(c.ELECTION, year)
        mid = time.time()
        elections.append("---- rest")
        s.calculate(t.NET, year)
        out.append(f"elect {mid - start:.2f} rest {time.time() - mid:.2f}")
    pytest.fail("\n".join(out + elections))
