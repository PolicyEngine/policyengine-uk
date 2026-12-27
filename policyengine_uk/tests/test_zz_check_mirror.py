"""Throwaway: three adults of 40 with £10,000 of gains, the £70,000 earner listed first or last."""
import json, os, subprocess, sys, tempfile
from pathlib import Path

import pytest

BASE = "6c0385914294ec17b1383a657db6980a1acd464f"
ROOT = Path(__file__).resolve().parents[2]
WORKER = r'''
import policyengine_uk, sys
from policyengine_uk import Simulation
assert policyengine_uk.__file__.startswith(sys.argv[1])
for pay in ((70000, 0, 0), (0, 0, 70000)):
    y = 2026
    people = {n: {"age": {y: 40}, "capital_gains_before_response": {y: 10000}, "employment_income": {y: e}, "is_claimant_or_partner": {y: True}, "is_benunit_head": {y: n != "A"}} for n, e in zip("ABC", pay)}
    s = Simulation(situation={"people": people, "benunits": {"f": {"members": ["A", "B"]}, "g": {"members": ["C"]}}, "households": {"h": {"members": ["A", "B", "C"], "region": {y: "WALES"}}}})
    print(pay, "rates", [round(float(x), 3) for x in s.calculate("marginal_tax_rate_on_capital_gains", y)], "tax", [round(float(x), 2) for x in s.calculate("capital_gains_tax", y)], "net", float(s.calculate("household_net_income", y)[0]))
'''


def test_table():
    tmp = Path(tempfile.mkdtemp())
    subprocess.run(["git", "fetch", "--depth", "1", "origin", BASE], cwd=ROOT, check=True)
    subprocess.run(["git", "worktree", "add", "--detach", str(tmp / "main"), BASE], cwd=ROOT, check=True)
    (tmp / "w.py").write_text(WORKER)
    T = []
    for t, d in (("main", tmp / "main"), ("now", ROOT)):
        r = subprocess.run([sys.executable, str(tmp / "w.py"), str(d)], cwd=tmp, env={**os.environ, "PYTHONPATH": str(d)}, capture_output=True, text=True)
        T += [f"{t}: {x}" for x in (r.stdout or r.stderr[-900:]).splitlines()]
    pytest.fail("\n".join(T), pytrace=False)
