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
def test_royalties_and_loan():
    HH = dict(country="ENGLAND", local_authority="OXFORD", region="SOUTH_EAST", savings=0, council_tax=1800)
    lab = [(roy, loan, rep, pay) for pay in (26000, 33000) for roy in (0, 1000.04) for loan in (0, 6000, 30000) for rep in (-1, 200)]
    cases = [({"a": dict(age=35, employment_income=pay, miscellaneous_income=roy, miscellaneous_income_from_royalties=roy, student_loan_counted_for_benefits=loan, employment_income_tax_paid=rep), "x": dict(age=3), "y": dict(age=5)}, CL, HH) for roy, loan, rep, pay in lab]
    for year in (2025, 2026):
        o = run(year, cases, ["universal_credit", "oxford_council_tax_reduction"])
        show_lines.append((year, [(l, round(a, 2), b) for l, a, b in zip(lab, *o.values())]))
    pytest.fail("\n".join(f"{y} {row}" for y, rows in show_lines for row in rows), pytrace=False)
show_lines = []
