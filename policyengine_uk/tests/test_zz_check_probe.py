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
def test_more():
    res = {}
    for year, la in ((2022, "NEWHAM"), (2023, "NEWHAM"), (2022, "MERTON"), (2024, "WESTMINSTER")):
        cs = [({"a": dict(age=40, employment_income=8000, ni_class_3=c)}, dict(would_claim_uc=False, claims_all_entitled_benefits=True), dict(country="ENGLAND", local_authority=la, savings=0, council_tax=1800)) for c in (0, 907.4)]
        res[(year, la)] = run(year, cs, ["simulated_council_tax_reduction_benunit"])["simulated_council_tax_reduction_benunit"]
    for year in (2024, 2025):
        cs = [({"a": dict(age=40, employment_income=p, ni_class_3=c)}, dict(would_claim_uc=True, claims_all_entitled_benefits=True, uc_housing_costs_element=10000, uc_deduction_rate=0), dict(country="ENGLAND", local_authority="OXFORD", savings=0, council_tax=1800)) for p in range(16000, 32000, 1500) for c in (0, 907.4)]
        o = run(year, cs, ["simulated_council_tax_reduction_benunit"])["simulated_council_tax_reduction_benunit"]
        res[(year, "OXFORD uc")] = [(16000 + 1500 * i, o[2 * i], o[2 * i + 1]) for i in range(len(o) // 2) if o[2 * i] != o[2 * i + 1]] or "none moved"
    show("more", res)
