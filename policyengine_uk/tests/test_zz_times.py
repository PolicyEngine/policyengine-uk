"""Throwaway timings."""

import subprocess
import sys
import time

import pytest

from policyengine_uk.tests import test_uc_carer_element_order as t
from policyengine_uk.utils import couple_carer_award as c


def test_times():
    out = []
    t.simulated(t.drawn_couples(5, 5), 2026).calculate(t.NET, 2026)
    for number in (1, 600):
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
    files = ["test_uc_carer_element_order", "test_household_subset"]
    try:
        r = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-n", "4", "--durations=30"]
            + [f"policyengine_uk/tests/{f}.py" for f in files],
            capture_output=True, text=True, timeout=1000,
        )
        text = r.stdout[-9000:]
    except subprocess.TimeoutExpired as e:
        text = (e.stdout or b"").decode()[-5000:]
    lines = [x[:230] for x in text.split("\n") if x.startswith(("FAILED", "E  ")) or "s call" in x or "passed" in x or "failed" in x or x.endswith("%]")]
    pytest.fail("\n".join(out + lines))
