"""Throwaway worker: python worker.py jobs.pkl out.pkl (package found through PYTHONPATH)."""
import pickle, sys, time, traceback
import numpy as np
t0 = time.time()
import policyengine_uk
from policyengine_uk import Simulation
SYS = policyengine_uk.system.system if hasattr(policyengine_uk, "system") else None
from policyengine_uk.system import system as S0
V = S0.variables

def build(job):
    y = job["year"]; P, B, H = {}, {}, {}
    force = job.get("force", {}); zero = job.get("zero", ()); n = 0
    for h, home in enumerate(job["homes"]):
        names = []
        for b, bu in enumerate(home["bus"]):
            mem = []
            for facts in bu["people"]:
                nm = f"p{n:05d}"; mem.append(nm); names.append(nm)
                f = dict(facts)
                for z in zero: f[z] = 0
                for k, arr in force.items(): f[k] = bool(arr[n])
                P[nm] = {k: {y: v} for k, v in f.items() if k in V}
                n += 1
            B[f"b{h:04d}_{b}"] = {"members": mem, **{k: {y: v} for k, v in bu.get("facts", {}).items() if k in V}}
        H[f"h{h:04d}"] = {"members": names, **{k: {y: v} for k, v in home["facts"].items() if k in V}}
    return Simulation(situation=dict(people=P, benunits=B, households=H), reform=job.get("reform"))

out = {"file": policyengine_uk.__file__, "import": time.time() - t0, "jobs": []}
for job in pickle.load(open(sys.argv[1], "rb")):
    t = time.time(); r = {"name": job["name"]}
    try:
        sim = build(job); r["v"] = {}
        for v in job["vars"]:
            if v in V: r["v"][v] = np.asarray(sim.calculate(v, job["year"]), dtype=float)
    except BaseException as e:
        r["error"] = type(e).__name__ + ": " + str(e)[:300] + " @ " + traceback.format_exc()[-500:].replace("\n", " | ")
    r["t"] = time.time() - t; out["jobs"].append(r)
    pickle.dump(out, open(sys.argv[2], "wb"))
