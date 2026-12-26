"""Throwaway timings."""

import cProfile
import io
import pstats
import subprocess
import sys
import time

import pytest

from policyengine_uk.tests import test_uc_carer_element_order as t
from policyengine_uk.utils import couple_carer_award as c


def test_times():
    out = []
    t.simulated(t.drawn_couples(5, 5), 2026).calculate(t.NET, 2026)
    for number in (40, 600):
        for year in (2026, 2018):
            s = t.simulated(t.drawn_couples(5, number), year)
            start = time.time()
            s.calculate(c.ELECTION, year)
            mid = time.time()
            s.calculate(t.NET, year)
            end = time.time()
            s = t.simulated(t.drawn_couples(5, number), year)
            s.set_input(c.ELECTION, year, s.calculate("person_id", year) % 2 == 0)
            b = time.time()
            s.calculate(t.NET, year)
            out.append(
                f"{number} {year} elect {mid - start:.2f} rest {end - mid:.2f} "
                f"no trial {time.time() - b:.2f}"
            )
            print(out[-1], file=sys.stderr, flush=True)
    s = t.simulated(t.drawn_couples(5, 600), 2026)
    p = cProfile.Profile()
    p.enable()
    s.calculate(c.ELECTION, 2026)
    p.disable()
    o = io.StringIO()
    pstats.Stats(p, stream=o).sort_stats("cumulative").print_stats(
        r"get_branch|formula|_total_with|household_subset|clone", 45
    )
    rows = [r[:130] for r in o.getvalue().split("\n")]
    pytest.fail("\n".join(out + rows))


def test_durations():
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-n", "3", "--durations=45",
         "-o", "faulthandler_timeout=200",
         "policyengine_uk/tests/test_uc_carer_element_order.py"],
        capture_output=True, text=True, timeout=1000,
    )
    pytest.fail(r.stdout[-7000:] + r.stderr[-3000:])
