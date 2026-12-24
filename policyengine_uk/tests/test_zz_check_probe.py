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
SCH = "gov.local_authorities.oxford.council_tax_reduction.universal_credit.in_effect"
OUT = ["universal_credit", "student_income_ends_uc_award", "council_tax_reduction_pensioner", "simulated_council_tax_reduction_benunit"]
LAS = (("MERTON", "ENGLAND"), ("NEWHAM", "ENGLAND"), ("KINGSTON_UPON_THAMES", "ENGLAND"), ("WESTMINSTER", "ENGLAND"), ("OXFORD", "ENGLAND"), ("CARDIFF", "WALES"), ("GLASGOW_CITY", "SCOTLAND"), ("BELFAST", "NORTHERN_IRELAND"), ("LEEDS", "ENGLAND"))

def fam(loan, n, pay, housing=0, hh=None, report=-1, a=5, b=8, age=35, **pp):
    p = dict(age=age, employment_income=pay, student_loan_counted_for_benefits=loan, uc_student_income_assessment_periods=n, **pp)
    if report >= 0:
        p["employment_income_tax_paid"] = report
    return ({"s": p, "x": dict(age=a), "y": dict(age=b)}, dict(uc_housing_costs_element=housing, **CL),
            dict(dict(country="ENGLAND", savings=0, council_tax=1800, local_authority="OXFORD", region="SOUTH_EAST"), **(hh or {})))

def short(year, cases, lab, extra=()):
    o = run(year, cases, OUT + list(extra))
    return " | ".join(f"{l} " + ",".join(str(round(x, 2)) if not isinstance(x, bool) else "FT"[x] for x in r) for l, r in zip(lab, zip(*o.values())))

@pytest.mark.parametrize("la,c", LAS)
def test_council(la, c):
    lab = ((0, 9), (6000, 9), (9000, 12), (6000, 1))
    show(la, {pay: short(2026, [fam(l, n, pay, hh=dict(local_authority=la, country=c)) for l, n in lab], lab) for pay in (12000, 26000)})

@pytest.mark.parametrize("year", [2025, 2026])
def test_mixed_age(year):
    cases = []; lab = []
    for la, c in (LAS[4], LAS[0], LAS[5], LAS[6]):
        for loan in (0, 5000, 20000):
            lab.append((la[:3], loan))
            cases.append(({"o": dict(age=70, state_pension=5000), "s": dict(age=40, employment_income=6000, student_loan_counted_for_benefits=loan, uc_student_income_assessment_periods=12)}, dict(uc_housing_costs_element=6000, **CL), dict(country=c, local_authority=la, savings=0, council_tax=1800)))
    show(f"mixed {year}", {"x": short(year, cases, lab, ["is_uc_eligible", "uc_maximum_amount"])})

@pytest.mark.parametrize("year,reform", [(2025, None), (2025, {SCH: {"2025": False}}), (2026, None), (2024, None)])
def test_payroll(year, reform):
    res = {}
    for pay in (30000, 32000, 33000):
        lab = [(l, n) for l, n in ((0, 9), (500, 9), (6000, 9), (6000, 12), (12000, 12), (20000, 12), (60000, 1))]
        o = run(year, [fam(l, n, pay, report=200, a=3, b=5) for l, n in lab], ["universal_credit", "oxford_council_tax_reduction"], reform)
        res[pay] = list(o.values())
    show(f"payroll {year} {bool(reform)}", res)

def test_nondep():
    # a student non-dependant on Universal Credit in the claimant's home
    cases = []
    s = {}
    for la, c in (LAS[4], LAS[0]):
        for loan in (0, 2000, 20000):
            P = {"h": {"age": {2026: 45}, "employment_income": {2026: 9000}}, "n": {"age": {2026: 30}, "student_loan_counted_for_benefits": {2026: loan}, "uc_student_income_assessment_periods": {2026: 12}}}
            sm = Simulation(situation={"people": P, "benunits": {"a": {"members": ["h"], "would_claim_uc": {2026: True}, "claims_all_entitled_benefits": {2026: True}}, "b": {"members": ["n"], "would_claim_uc": {2026: True}, "claims_all_entitled_benefits": {2026: True}}},
                "households": {"x": {"members": ["h", "n"], "country": {2026: c}, "local_authority": {2026: la}, "savings": {2026: 0}, "council_tax": {2026: 1800}}}})
            s[(la, loan)] = [[round(float(x), 2) for x in sm.calculate(v, 2026)] for v in ("universal_credit", "simulated_council_tax_reduction_benunit")]
    show("nondep", s)

def test_cap_periods():
    lab = ((0, 9), (2600, 9), (8000, 9), (10000, 9), (12000, 9), (12000, 12))
    show("cap", {"x": short(2026, [fam(l, n, 0, housing=21000, hh=dict(region="LONDON", local_authority="MERTON")) for l, n in lab], lab, ["uc_benefit_cap", "uc_benefit_cap_welfare_benefits"])})
