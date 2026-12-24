import json
import numpy as np
import pytest
from policyengine_uk import Simulation

def sit(year, cases):
    """cases: list of (people dict, benunit dict, household dict), all in one simulation."""
    P, B, H = {}, {}, {}
    for i, (people, bu, hh) in enumerate(cases):
        ids = []
        for n, a in people.items():
            k = f"{n}{i}"; ids.append(k)
            P[k] = {v: {year: x} for v, x in a.items()}
        B[f"b{i}"] = {"members": ids, **{v: {year: x} for v, x in bu.items()}}
        H[f"h{i}"] = {"members": ids, **{v: {year: x} for v, x in hh.items()}}
    return {"people": P, "benunits": B, "households": H}

def run(year, cases, variables, reform=None):
    s = Simulation(situation=sit(year, cases), reform=reform)
    out = {}
    for v in variables:
        a = np.asarray(s.calculate(v, year))
        if len(a) != len(cases):
            a = np.asarray(s.calculate(v, year, map_to="benunit"))
        out[v] = [round(float(x), 6) if a.dtype != bool else bool(x) for x in a]
    return out

def show(title, out):
    lines = [title] + [f"{k}: {v}" for k, v in out.items()]
    pytest.fail("\n".join(lines), pytrace=False)
CL = dict(would_claim_uc=True, claims_all_entitled_benefits=True, uc_deduction_rate=0, uc_housing_costs_element=0)
def one(pay, misc=0, roy=0, tr=0, op=0, odd=0, rep=-1, age=35, child=True, hh=None, bu=None, **x):
    p = dict(age=age, employment_income=pay, miscellaneous_income=misc, miscellaneous_income_from_royalties=roy, miscellaneous_income_from_trusts=tr, miscellaneous_income_from_overseas_pensions=op, income_not_otherwise_charged=odd, **x)
    if rep >= 0: p["employment_income_tax_paid"] = rep
    people = {"a": p}
    if child: people["c"] = dict(age=5)
    return (people, dict(CL, **(bu or {})), dict(dict(country="ENGLAND", region="SOUTH_EAST", council_tax=0, savings=0), **(hh or {})))
V = ["uc_earned_income_before_work_allowance", "uc_unearned_income", "universal_credit"]

def test_reviewer():
    show("P1 3930.36; P2 5380.40 (and unsplit); trust 4438.80", run(2026, [one(15600, 1800.04, 1000.04, odd=800, rep=700, age=40), one(15600, 100, 100, rep=900), one(15600, 100, 0, rep=900), one(0, 1200, child=False, age=40)], V))

def sweep(lo, hi, odd_lo, odd_hi, n=250, seed=0, year=2026):
    r = np.random.default_rng(seed)
    cases = []; want = []
    for i in range(n):
        ro = round(float(r.uniform(lo, hi)), 2); od = round(float(r.uniform(odd_lo, odd_hi)), 2)
        cases.append(one(15600, round(ro + od, 2), ro, odd=od, rep=700)); want.append(15600 + od - 700)
    o = run(year, cases, ["uc_earned_income_before_work_allowance"])["uc_earned_income_before_work_allowance"]
    return [round(w - x, 2) for w, x in zip(want, o)]

def test_sweeps():
    res = {}
    for name, a in dict(low=(1, 8000, 1, 1000), mid=(8000, 32000, 1, 1000), high=(33000, 60000, 1, 1000), over=(1, 32000, 1000.01, 1000.09)).items():
        d = np.array(sweep(*a)); vals, cnt = np.unique(np.round(d, 1), return_counts=True)
        res[name] = dict(zip([str(x) for x in vals[:8]], [int(c) for c in cnt[:8]]))
    show("pay NI = report used; other = report rejected", res)

def test_other_people():
    # partner's royalties must not change the claimant's report; other household's too
    H = dict(CL)
    c = [({"a": dict(age=35, employment_income=15600, employment_income_tax_paid=700), "p": dict(age=33, employment_income=9000, miscellaneous_income=1000.04 + 500, miscellaneous_income_from_royalties=1000.04, income_not_otherwise_charged=500, **x)}, H, dict(country=n, savings=0, council_tax=1800, local_authority=la))
         for n, la in (("ENGLAND", "OXFORD"), ("SCOTLAND", "GLASGOW_CITY"), ("WALES", "CARDIFF"), ("NORTHERN_IRELAND", "BELFAST")) for x in ({}, dict(employment_income_tax_paid=0))]
    show("couples", run(2026, c, V + ["simulated_council_tax_reduction_benunit"]))

def test_years_reform():
    c = [one(15600, 1800.04, 1000.04, odd=800, rep=700), one(15600, 1800.04, 1000.04, odd=800), one(15600, -500, 1000), one(15600, 1000, 3000)]
    res = {y: run(y, c, V) for y in (2018, 2023, 2025, 2028)}
    res["TA0"] = run(2026, c, V, {"gov.hmrc.income_tax.allowances.trading_allowance": {"2026": 0}})
    show("years", {f"{k} {v}": x for k, d in res.items() for v, x in d.items()})
