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
CL = dict(would_claim_uc=True, claims_all_entitled_benefits=True, uc_deduction_rate=0)
@pytest.mark.parametrize("year", [2025, 2026])
def test_mixed(year):
    cases = []; lab = []
    for la, c in (("OXFORD", "ENGLAND"), ("MERTON", "ENGLAND"), ("CARDIFF", "WALES"), ("GLASGOW_CITY", "SCOTLAND")):
        for loan in (0, 5000, 20000):
            lab.append((la[:3], loan))
            cases.append(({"o": dict(age=70, state_pension=5000), "s": dict(age=60, employment_income=6000, student_loan_counted_for_benefits=loan, uc_student_income_assessment_periods=12)}, dict(uc_housing_costs_element=6000, **CL), dict(country=c, local_authority=la, savings=0, council_tax=1800)))
    o = run(year, cases, ["universal_credit", "is_uc_eligible", "council_tax_reduction_pensioner", "simulated_council_tax_reduction_benunit", "pension_credit", "student_income_ends_uc_award", "is_mixed_age_couple"])
    show(f"mixed {year}", {l: x for l, x in zip(map(str, lab), zip(*o.values()))})
