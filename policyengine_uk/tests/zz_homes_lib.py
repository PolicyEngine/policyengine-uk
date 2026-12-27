"""Throwaway: run made-up homes on this tree and on main, side by side."""
import json, os, subprocess, sys, tempfile
from pathlib import Path

BASE = "6c0385914294ec17b1383a657db6980a1acd464f"
ROOT = Path(__file__).resolve().parents[2]
WORKER = r'''
import json, sys
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation
assert policyengine_uk.__file__.startswith(sys.argv[3]), policyengine_uk.__file__
jobs = json.load(open(sys.argv[1]))
out = []
for job in jobs:
    year = job["year"]
    sit = {"people": {}, "benunits": {}, "households": {}}
    for h, home in enumerate(job["homes"]):
        members = []
        for f, fam in enumerate(home["families"]):
            names = []
            for i, person in enumerate(fam["people"]):
                n = f"p{h}_{f}_{i}"; names.append(n)
                sit["people"][n] = {k: {year: v} for k, v in person.items()}
            sit["benunits"][f"b{h}_{f}"] = {"members": names, **{k: {year: v} for k, v in fam.get("inputs", {}).items()}}
            members += names
        sit["households"][f"h{h}"] = {"members": members, **{k: {year: v} for k, v in home["inputs"].items()}}
    sim = Simulation(situation=sit)
    res = {}
    for name in job["household"]:
        res[name] = [float(x) for x in np.asarray(sim.calculate(name, year, map_to="household"))]
    for name in job["benunit"]:
        res["bu:" + name] = [float(x) for x in np.asarray(sim.calculate(name, year, map_to="benunit"))]
    for name in job.get("person", []):
        res["p:" + name] = [float(x) for x in np.asarray(sim.calculate(name, year))]
    out.append(res)
json.dump(out, open(sys.argv[2], "w"))
'''

def main_tree():
    import fcntl
    where = Path(tempfile.gettempdir()) / "main-tree-6c03"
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
        r = subprocess.run([sys.executable, str(d / "worker.py"), str(d / "in.json"), str(d / "out.json"), str(tree)],
            cwd=d, env={**os.environ, "PYTHONPATH": str(tree)}, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-3000:]
        return json.loads((d / "out.json").read_text())
