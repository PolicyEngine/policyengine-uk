"""Throwaway: run drawn homes in the package found on PYTHONPATH and save the results."""
import pickle, sys, warnings
warnings.filterwarnings("ignore")
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation

tree, src, dst = sys.argv[1:4]
assert policyengine_uk.__file__.startswith(tree), policyengine_uk.__file__


def simulate(homes, year, reform):
    P, B, H = {}, {}, {}
    for h, home in enumerate(homes):
        names = []
        for u, unit in enumerate(home["units"]):
            own = []
            for i, person in enumerate(unit["people"]):
                n = f"h{h}u{u}p{i}"
                P[n] = {k: {year: v} for k, v in person.items()}
                own.append(n)
            B[f"h{h}u{u}"] = {"members": own, **{k: {year: v} for k, v in unit.get("at", {}).items()}}
            names += own
        H[f"h{h}"] = {"members": names, **{k: {year: v} for k, v in home.get("at", {}).items()}}
    return Simulation(situation=dict(people=P, benunits=B, households=H), reform=reform)


jobs = pickle.load(open(src, "rb"))
out = {}
for key, job in jobs.items():
    sim = simulate(job["homes"], job["year"], job.get("reform"))
    got = {}
    for v in job["vars"]:
        if v not in sim.tax_benefit_system.variables:
            continue
        x = sim.calculate(v, job["year"])
        x = np.asarray(x)
        got[v] = (sim.tax_benefit_system.variables[v].entity.key, x.astype(float) if x.dtype.kind in "fbiu" else x.astype(str))
    out[key] = got
pickle.dump(out, open(dst, "wb"))
