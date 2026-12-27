"""Throwaway: run made-up homes on this tree and on main, side by side."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = "6c0385914294ec17b1383a657db6980a1acd464f"
ROOT = Path(__file__).resolve().parents[2]
WORKER = r'''
import json, sys, traceback
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation
from policyengine_core.data import Dataset
from policyengine_core.model_api import Reform, Variable
from policyengine_core.periods import MONTH, YEAR
from policyengine_uk.entities import Person
assert policyengine_uk.__file__.startswith(sys.argv[3]), policyengine_uk.__file__
W = "lifetime_isa_withdrawals"

def variable_reform(**extra):
    body = dict(value_type=float, entity=Person, label="Gross Lifetime ISA withdrawals", definition_period=YEAR)
    body.update(extra)
    new = type(W, (Variable,), body)
    class change(Reform):
        def apply(self):
            self.update_variable(new)
    return change

class neutral(Reform):
    def apply(self):
        self.neutralize_variable(W)

REFORMS = {
    None: lambda: None,
    "adds": lambda: variable_reform(adds=["savings_interest_income"]),
    "subtracts": lambda: variable_reform(adds=["savings_interest_income"], subtracts=["dividend_income"]),
    "formula": lambda: variable_reform(formula=lambda person, period, parameters: person.filled_array(8000)),
    "formula_2028": lambda: variable_reform(formula_2028=lambda person, period, parameters: person.filled_array(8000)),
    "monthly": lambda: variable_reform(definition_period=MONTH),
    "neutralised": lambda: neutral,
    "charge 20%": lambda: {"gov.hmrc.isa.lifetime.withdrawal_charge": 0.2},
    "charge 20% from 2027": lambda: {"gov.hmrc.isa.lifetime.withdrawal_charge": {"2027-04-06.2100-12-31": 0.2}},
    "taper 40%": lambda: {"gov.dwp.universal_credit.means_test.reduction_rate": 0.4},
}

def build(job):
    if "dataset" in job:
        class Records(Dataset):
            def __init__(self): pass
            def load_dataset(self): return job["dataset"]
        return Simulation(dataset=Records())
    return Simulation(situation=job["situation"], reform=REFORMS[job.get("reform")]())

def value(sim, name, period, level):
    a = sim.calculate(name, period, map_to=level) if level else sim.calculate(name, period)
    a = getattr(a, "decode_to_str", lambda: a)() if a.dtype.kind not in "biuf" else a
    return [round(float(x), 2) if np.asarray(a).dtype.kind in "biuf" else str(x) for x in np.asarray(a)]

def do(job):
    sim = build(job)
    years = job["years"]
    mode = job.get("mode", "forward")
    if mode == "late":
        for name, _ in job["read"]:
            for y in years: sim.calculate(name, y)
        for name, period, values in job["later"]: sim.set_input(name, period, values)
    if mode == "backward": years = years[::-1]
    if mode == "clone": sim = sim.clone()
    if mode == "branch": sim = sim.get_branch("other")
    out = {}
    for y in years:
        for name, level in job["read"]:
            try: out[f"{name} {y}"] = value(sim, name, y, level)
            except Exception as e: out[f"{name} {y}"] = "ERR " + repr(e)[:150]
    for path in job.get("parameters", []):
        for y in job["years"]:
            node = sim.tax_benefit_system.parameters
            try:
                for part in path.split("."):
                    node = getattr(node, part) if "[" not in part else getattr(node, part.split("[")[0])[int(part.split("[")[1][:-1])]
                out[f"@{path} {y}"] = float(node(f"{y}-04-30"))
            except Exception as e: out[f"@{path} {y}"] = "ERR " + repr(e)[:120]
    return out

out = []
for job in json.load(open(sys.argv[1])):
    try: out.append(do(job))
    except Exception as e: out.append({"ERR": repr(e)[:300]})
json.dump(out, open(sys.argv[2], "w"))
'''


def main_tree():
    import fcntl

    where = Path(tempfile.gettempdir()) / "main-tree"
    with open(str(where) + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not (where / "policyengine_uk").exists():
            subprocess.run(["git", "fetch", "--depth", "1", "origin", BASE], cwd=ROOT, check=True)
            subprocess.run(["git", "worktree", "add", "--detach", str(where), BASE], cwd=ROOT, check=True)
    return where


def run(tree, jobs):
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "worker.py").write_text(WORKER)
        (d / "in.json").write_text(json.dumps(jobs))
        r = subprocess.run(
            [sys.executable, str(d / "worker.py"), str(d / "in.json"), str(d / "out.json"), str(tree)],
            cwd=d, env={**os.environ, "PYTHONPATH": str(tree)}, capture_output=True, text=True,
        )
        assert r.returncode == 0, r.stderr[-3000:]
        return json.loads((d / "out.json").read_text())


def show(lines):
    text = "\n".join(piece for line in lines for piece in [line[i : i + 370] for i in range(0, max(len(line), 1), 370)])
    import pytest

    pytest.fail("\n" + text, pytrace=False)
