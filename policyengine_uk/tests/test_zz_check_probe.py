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
SCH = "gov.local_authorities.oxford.council_tax_reduction.universal_credit.in_effect"
CL = dict(would_claim_uc=True, claims_all_entitled_benefits=True, uc_deduction_rate=0, uc_housing_costs_element=0)
HH = dict(country="ENGLAND", region="SOUTH_EAST", local_authority="OXFORD", council_tax=1800, savings=0)
V = ["universal_credit", "council_tax_reduction_tax_deduction", "council_tax_reduction_applicable_income", "oxford_council_tax_reduction"]

@pytest.mark.parametrize("year,lim", [(2025, 500), (2026, 480), (2024, 500)])
def test_fractions(year, lim):
    ys = [lim * 52 + d for d in (-.52, 0, .25, .27, .52, .60)]
    cs = [({"a": dict(age=35)}, dict(council_tax_reduction_applicable_income=y, council_tax_reduction_universal_credit_award=False), HH) for y in ys]
    show(f"fractions {year}: 1800,1800,1800,1350,1350,1350", run(year, cs, ["oxford_council_tax_reduction"]))

def lone(pay, rep, cc=0, hh=None, claim=True, **x):
    p = dict(age=35, employment_income=pay, **x)
    if rep is not None: p["employment_income_tax_paid"] = rep
    return ({"a": p, "b": dict(age=3, childcare_expenses=cc), "c": dict(age=5)}, dict(CL, would_claim_uc=claim), dict(HH, **(hh or {})))

@pytest.mark.parametrize("year", [2024, 2025, 2026, 2027])
def test_payroll(year):
    cs = [lone(32000, 200), lone(32000, None), lone(38000, 6080, 100), lone(38000, None, 100), lone(20000, 200), lone(20000, None), lone(32000, 200, claim=False), lone(32000, 0), lone(32000, 40000),
          lone(32000, 200, hh=dict(local_authority="MERTON")), lone(32000, 200, private_pension_income=3000)]
    j = run(year, cs, V)
    al = [run(year, [c], V) for c in cs[:3]]
    j["alone[:3]"] = [tuple(a[v][0] for v in V) for a in al]
    show(f"payroll {year}: 32k/200, none, 38k tfc 6080, none, 20k/200, none, noclaim, 0, 40000, Merton, pension", j)

def test_couples():
    cs = [({"a": dict(age=35, employment_income=20000, **a), "p": dict(age=33, employment_income=15000, **b)}, CL, HH) for a in ({}, dict(employment_income_tax_paid=100)) for b in ({}, dict(employment_income_tax_paid=100))]
    show("couples none/p/a/both", run(2025, cs, V))

def test_real_boundary():
    # employment only, no claim: net = pay - 20%(pay-12570) - 8%(pay-12570)
    res = {}
    for year, lim in ((2025, 500), (2026, 480)):
        t = [(lim * 52 + d - .28 * 12570.0) / .72 for d in (0, .52, 1)]
        res[year] = run(year, [lone(round(x, 2), None, claim=False) for x in t], V)
    show("boundary", {f"{k} {v}": x for k, d in res.items() for v, x in d.items()})
