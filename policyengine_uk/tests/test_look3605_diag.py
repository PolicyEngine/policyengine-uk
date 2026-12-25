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
homes = fixed() + drawn(220, 3605 + year)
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
res = []
for v in ([first] if first != 'all' else VARS):
    if v not in sim.tax_benefit_system.variables: continue
    deepest[0] = 0
    try:
        sim.calculate(v, year)
        res.append(f"{v[:28]}:{deepest[0]}")
    except Exception as e:
        t = str(e).splitlines()
        print('FAIL', v, year, type(e).__name__, t[0][:160], 'depth', deepest[0])
        names = [l.strip(' -') for l in t[1:]]
        short = ' > '.join(n.replace('income_tax', 'IT').replace(' ' + str(year), '').replace('marriage_allowance', 'MA').replace('legacy_means_test', 'LMT').replace('means_test_adjusted_inputs', 'mtai') for n in names)
        print('STACK', len(names), short)
        break
print(' '.join(x for x in res if int(x.split(':')[1]) > 200))
"""


@pytest.mark.parametrize("year", [2018, 2020, 2022, 2025])
@pytest.mark.parametrize("main", [True, False])
def test_depth(year, main, tmp_path):
    root = tree(tmp_path, main)
    (root / "diag.py").write_text(CODE)
    lines = [f"## {'main' if main else 'repair'} {year}"]
    for first, limit in (("all", "6000"), ("household_net_income", "6000"), ("housing_benefit", "6000"), ("council_tax_benefit", "6000")):
        r = subprocess.run([sys.executable, "diag.py", str(year), first, limit], cwd=root, env={**os.environ, "PYTHONPATH": str(root)}, capture_output=True, text=True)
        out = r.stdout + r.stderr[-300:]
        for line in out.splitlines():
            lines += [line[i:i + 380] for i in range(0, min(len(line), 4200), 380)]
    assert False, "\n" + "\n".join(lines)
