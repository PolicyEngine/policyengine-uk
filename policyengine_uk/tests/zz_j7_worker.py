"""Throwaway: run cases on the tree given by PYTHONPATH. Not for merging."""

import json
import sys
import time

sys.path.insert(0, sys.argv[1])
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation

assert policyengine_uk.__file__.startswith(sys.argv[2]), policyengine_uk.__file__
from policyengine_uk.system import system

sys.path.insert(0, sys.argv[1])
import zz_j7_law as L

OUT = ["working_tax_credit", "child_tax_credit", "household_net_income", "cost_of_living_means_tested_payment",
       "tax_free_childcare", "scottish_child_payment", "housing_benefit", "council_tax_benefit", "best_start_foods",
       "targeted_childcare_entitlement", "extended_childcare_entitlement", "winter_fuel_allowance",
       "benefit_cap_reduction", "northern_ireland_benefit_cap_payment", "pension_credit", "tv_licence", "free_school_meals",
       "best_start_grant", "WTC_childcare_element", "tax_credits_reduction"]


def pence(sim, v, y):
    return [round(float(x) * 100) for x in np.asarray(sim.calculate(v, y, map_to="household"), float)]


def run(job):
    if job["kind"] in ("draw", "edge", "time"):
        fams = getattr(L, "edge" if job["kind"] == "edge" else "draw")(job["y"], job["n"], job["seed"])
        sim = Simulation(situation=L.situation(fams, job["entered"]))
        t = time.perf_counter()
        if job["kind"] == "time":
            sim.calculate("household_net_income", job["y"])
            return time.perf_counter() - t
        return {v: pence(sim, v, job["y"]) for v in OUT}
    s = job["situation"]
    for group in ("people", "benunits", "households"):
        for e in s[group].values():
            for k in [k for k in e if k != "members" and k not in system.variables]:
                del e[k]
    sim = Simulation(situation=s)
    out = {}
    for v in OUT + job.get("extra", []):
        if v in system.variables:
            out[v] = round(float(np.asarray(sim.calculate(v, job["y"]), float).sum()), 3)
    return out


jobs = json.load(open(sys.argv[3]))
res = {}
for k, job in jobs.items():
    try:
        res[k] = run(job)
    except Exception as e:
        res[k] = {"error": f"{type(e).__name__}: {e}"[:200]}
    json.dump(res, open(sys.argv[4], "w"))
