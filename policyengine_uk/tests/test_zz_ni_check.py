"""Throwaway table: directors and employees just over the yearly threshold."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from zz_side_lib import ROOT, main_tree, run

WORKER = r'''
import json, sys
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation
assert policyengine_uk.__file__.startswith(sys.argv[3]), policyengine_uk.__file__
out = []
for year, pay, director, reform in json.load(open(sys.argv[1])):
    sim = Simulation(situation={"people": {"a": {"age": {year: 35}, "employment_income": {year: pay}, "is_full_year_category_a_director": {year: director}}}, "benunits": {"u": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}}, reform={k: {"2015-01-01.2031-12-31": v} for k, v in reform.items()})
    out.append(float(np.asarray(sim.calculate("ni_class_1_employee", year)).sum()))
json.dump(out, open(sys.argv[2], "w"))
'''
def test_directors():
    S = "gov.hmrc.national_insurance.class_1.employee_scale"
    jobs = [[2026, pay, d, {S + "[2].threshold": 0, S + "[2].rate": rate}] for rate in (.02, .08, .12) for d in (True, False) for pay in (12570, 12573, 12576, 12580)]
    old, new = (run(t, WORKER, jobs) for t in (main_tree(), ROOT))
    lines = []
    for (y, pay, d, r), o, n in zip(jobs, old, new):
        rate = list(r.values())[1]; law = rate * pay if pay > (12570 if d else 12576) else 0
        lines.append(f"rate {rate} director {d} pay {pay}: main {o:.2f} now {n:.2f} law {law:.2f} {'FURTHER' if abs(n - law) > abs(o - law) + .02 else ''}")
    raise AssertionError("\n" + "\n".join(lines))
