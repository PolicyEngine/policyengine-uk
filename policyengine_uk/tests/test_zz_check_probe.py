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

def fam(loan, n, pay, housing=0, hh=None, report=-1, a=5, b=8, age=35, **pp):
    p = dict(age=age, employment_income=pay, student_loan_counted_for_benefits=loan, uc_student_income_assessment_periods=n, **pp)
    if report >= 0:
        p["employment_income_tax_paid"] = report
    return ({"s": p, "x": dict(age=a), "y": dict(age=b)}, dict(uc_housing_costs_element=housing, **CL),
            dict(dict(country="ENGLAND", savings=0, council_tax=1800, local_authority="OXFORD", region="SOUTH_EAST"), **(hh or {})))

@pytest.mark.parametrize("year,reform", [(2025, None), (2025, {SCH: {"2025": False}}), (2026, None)])
def test_oxford_payroll(year, reform):
    # earnings end the award; the tax reported is 200; a loan must not move Oxford
    out = {}
    for pay in (32000, 33000):
        c = [fam(l, 12, pay, report=200, a=3, b=5) for l in (0, 6000, 20000)]
        o = run(year, c, OUT + ["council_tax_reduction_tax_deduction"], reform)
        out[pay] = o
    show(f"payroll {year} {bool(reform)} loans 0/6000/20000", {f"{k} {v}": x for k, d in out.items() for v, x in d.items()})

@pytest.mark.parametrize("year", [2025, 2026])
def test_mixed_age(year):
    cases = []; lab = []
    for la, c in (("OXFORD", "ENGLAND"), ("MERTON", "ENGLAND"), ("CARDIFF", "WALES"), ("GLASGOW_CITY", "SCOTLAND")):
        for loan in (0, 5000, 20000):
            lab.append((la[:5], loan))
            cases.append(({"o": dict(age=70, state_pension=9000), "s": dict(age=40, student_loan_counted_for_benefits=loan, uc_student_income_assessment_periods=12)}, dict(uc_housing_costs_element=3000, **CL), dict(country=c, local_authority=la, savings=0, council_tax=1800)))
    o = run(year, cases, OUT)
    show(f"mixed age {year}", {str(l): x for l, x in zip(lab, zip(*o.values()))})

def test_cap():
    cases = [fam(l, n, 0, housing=21000, hh=dict(region="LONDON", local_authority="MERTON")) for l, n in ((0, 9), (8000, 9), (12000, 9), (12000, 12), (18000, 9))]
    show("cap: loan,n = 0; 8000,9; 12000,9; 12000,12; 18000,9", run(2026, cases, OUT + ["universal_credit_pre_benefit_cap", "uc_award_lost_to_student_income"]))

def test_councils():
    cases = []; lab = []
    for la, c in (("MERTON", "ENGLAND"), ("NEWHAM", "ENGLAND"), ("KINGSTON_UPON_THAMES", "ENGLAND"), ("WESTMINSTER", "ENGLAND"), ("OXFORD", "ENGLAND"), ("CARDIFF", "WALES"), ("GLASGOW_CITY", "SCOTLAND"), ("BELFAST", "NORTHERN_IRELAND"), ("LEEDS", "ENGLAND")):
        for l, n in ((0, 9), (6000, 9), (9000, 12), (6000, 1)):
            lab.append((la[:6], l, n)); cases.append(fam(l, n, 26000, hh=dict(local_authority=la, country=c)))
    o = run(2026, cases, OUT)
    show("councils", {str(l): x for l, x in zip(lab, zip(*o.values()))})

def test_odd_inputs():
    cases = [fam(l, n, 19500) for l, n in ((2600, 0), (2600, -3), (2600, 13), (2600, 24), (-500, 9), (990, 9), (990.01, 9), (1e6, 9))]
    cases += [fam(0, 9, 19500, student_grant_counted_for_benefits=2600)]
    show("0,-3,13,24 periods; -500; 990; 990.01; 1e6; grant", run(2026, cases, ["universal_credit", "uc_student_income_reduction", "oxford_council_tax_reduction"]))

def test_equality_sweep():
    c0 = [fam(0, 12, 19000 + 137 * i) for i in range(50)]
    a0 = run(2026, c0, ["universal_credit"])["universal_credit"]
    res = {}
    for n in (12, 9):
        cs = [fam(round(round(a, 2) * n / 12 + n * 110, 2), n, 19000 + 137 * i) for i, a in enumerate(a0)]
        u = run(2026, cs, ["universal_credit", "student_income_ends_uc_award"])
        want = [round(a * (12 - n) / 12, 2) for a in a0]
        res[n] = dict(tiny=sum(0 < x < .005 for x in u["universal_credit"]), maxerr=max(abs(x - w) for x, w in zip(u["universal_credit"], want)), ends=sum(u["student_income_ends_uc_award"]))
    show("equality", res)

def test_joint_and_alone():
    c = [fam(6000, 9, 26000), fam(0, 9, 26000), fam(2600, 1, 19500), fam(12000, 9, 0, housing=21000)]
    j = run(2026, c, OUT + ["uc_unearned_income"])
    al = [run(2026, [x], OUT + ["uc_unearned_income"]) for x in c]
    show("joint vs alone", {k: (j[k], [x[k][0] for x in al]) for k in j})

def test_reform_and_years():
    un = {"gov.dwp.universal_credit.means_test.reduction_rate": {"2026": 0.63}}
    c = [fam(6000, 9, 26000), fam(0, 9, 26000)]
    res = {"taper63": run(2026, c, OUT, un)}
    for y in (2015, 2019, 2021, 2024, 2028):
        res[y] = run(y, c + [fam(6000, 9, 12000, hh=dict(country="SCOTLAND", local_authority="GLASGOW_CITY")), fam(16000, 12, 12000, hh=dict(country="SCOTLAND", local_authority="GLASGOW_CITY"))], OUT)
    show("reform/years", {f"{k} {v}": x for k, d in res.items() for v, x in d.items()})

def test_tfc():
    c = [fam(l, 9, 38000, report=6120, a=3, b=5) for l in (0, 2000)]
    for x in c: x[0]["x"]["childcare_expenses"] = 100
    show("tfc loan 0/2000", run(2025, c, OUT + ["forgoes_universal_credit_for_tax_free_childcare", "uc_maximum_amount", "uc_income_reduction"]))
