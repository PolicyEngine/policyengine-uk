"""Throwaway look: how deep the calculation goes, by year and by the variable asked for first."""
import os
import re
import subprocess
import sys

import pytest

from policyengine_uk.tests.test_look3605 import tree

CODE = """
import sys, re
import sys
sys.path.insert(0, '.')
from homes import drawn, fixed, situation, VARS
from policyengine_uk import Simulation
year, first, limit = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
homes = fixed() + drawn(60, 3605 + year)
if limit: sys.setrecursionlimit(limit)
sim = Simulation(situation=situation(year, homes))
print('limit', sys.getrecursionlimit())
deepest = [0, '']
orig = sim.__class__.calculate
def depth():
    f, n = sys._getframe(), 0
    while f: f, n = f.f_back, n + 1
    return n
import policyengine_core.simulations.simulation as m
run = m.Simulation._run_formula
def patched(self, variable, population, period):
    d = depth()
    if d > deepest[0]:
        deepest[0], deepest[1] = d, ' > '.join(f"{x['name']}@{x['branch_name']}" if isinstance(x, dict) else str(x) for x in self.tracer.stack[-0:])
    return run(self, variable, population, period)
m.Simulation._run_formula = patched
try:
    v = sim.calculate(first, year)
    print('OK', first, year, 'depth', deepest[0], 'sum', float(v.sum()))
except Exception as e:
    s = str(e).splitlines()
    print('FAIL', first, year, type(e).__name__, s[0][:200], 'depth', deepest[0])
    names = [l.strip(' -') for l in s[1:]]
    print('STACK', len(names), ' > '.join(n.replace('income_tax', 'IT').replace(str(year), '') for n in names))
"""


@pytest.mark.parametrize("year", [2018, 2019, 2023, 2026])
@pytest.mark.parametrize("main", [True, False])
def test_depth(year, main, tmp_path):
    root = tree(tmp_path, main)
    (root / "diag.py").write_text(CODE)
    lines = [f"## {'main' if main else 'repair'} {year}"]
    for first in ("income_support_applicable_income", "household_net_income", "gov_spending"):
        r = subprocess.run([sys.executable, "diag.py", str(year), first, "0"], cwd=root, env={**os.environ, "PYTHONPATH": str(root)}, capture_output=True, text=True)
        out = r.stdout + r.stderr[-300:]
        for line in out.splitlines():
            lines += [line[i:i + 380] for i in range(0, min(len(line), 3400), 380)]
    assert False, "\n" + "\n".join(lines)
