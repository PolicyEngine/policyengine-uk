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
W = dict(would_claim_uc=False, would_claim_pc=True, claims_all_entitled_benefits=True)
V = ["pension_credit_income", "guarantee_credit", "in_receipt_of_guarantee_credit", "savings_credit", "pension_credit", "housing_benefit", "simulated_council_tax_reduction_benunit"]

def couple(c3):
    return ({"c": dict(age=75, state_pension=2519.59, pension_credit_reported=100, would_claim_marriage_allowance=False),
             "p": dict(age=62, self_employment_income=13310.86, would_claim_marriage_allowance=False, ni_class_3=c3)}, W,
            dict(country="WALES", region="WALES", tenure_type="RENT_FROM_COUNCIL", rent=7800, council_tax=2000, savings=20000))

def test_reviewer():
    show("couple 2023 c3=0, c3=907.4", run(2023, [couple(0), couple(907.4)], V))

def test_reviewer2():
    show("80yo and mixed couple 2025, class3 0/907.4", run(2025, [
        ({"a": dict(age=80, state_pension=11600, spousal_maintenance_income=1200, ni_class_3=c)}, W, dict(savings=0)) for c in (0, 907.4)] + [
        ({"a": dict(age=77, state_pension=11000, private_pension_income=6700, spousal_maintenance_income=1200, pension_credit_reported=100), "b": dict(age=62, ni_class_3=c)}, W, dict(savings=0)) for c in (0, 907.4)], V))

@pytest.mark.parametrize("year,limit", [(2023, None), (2025, None), (2026, None)])
def test_sc_top(year, limit):
    from policyengine_uk import CountryTaxBenefitSystem
    s = Simulation(situation=sit(year, [({"a": dict(age=80, state_pension=9000)}, W, dict(savings=0))]))
    p = s.tax_benefit_system.parameters(f"{year}-06-01").gov.dwp.pension_credit
    mg = float(p.guarantee_credit.minimum_guarantee.SINGLE); th = float(p.savings_credit.threshold.SINGLE)
    top = 52 * (mg + 1.5 * (mg - th))
    cases = []
    for j in range(60):
        pp = round(300 + 53.37 * j, 2)
        cases.append(({"a": dict(age=80, state_pension=round(round(top, 2) - pp, 2), private_pension_income=pp)}, W, dict(savings=0, country="WALES", region="WALES", rent=7800, tenure_type="RENT_FROM_COUNCIL", council_tax=2000)))
    o = run(year, cases, ["pension_credit_income", "income_tax", "savings_credit", "pension_credit", "in_receipt_of_savings_credit_only", "tv_licence_free_licence_share"])
    sc = np.array(o["savings_credit"])
    tiny = (sc > 0) & (sc < 0.005)
    show(f"sc top {year} mg {mg} th {th} top {top}", dict(tiny=int(tiny.sum()), n=len(sc), sc=o["savings_credit"][:8], inc=o["pension_credit_income"][:6], tax=o["income_tax"][:3], receipt=sum(o["in_receipt_of_savings_credit_only"])))

@pytest.mark.parametrize("year", [2024, 2026])
def test_ctr(year):
    cases = []
    lab = []
    for uc in (False, True):
        for la, c in (("MERTON", "ENGLAND"), ("NEWHAM", "ENGLAND"), ("KINGSTON_UPON_THAMES", "ENGLAND"), ("WESTMINSTER", "ENGLAND"), ("OXFORD", "ENGLAND"), ("CARDIFF", "WALES"), ("GLASGOW_CITY", "SCOTLAND")):
            for c3 in (0, 907.4):
                lab.append((la[:6], uc, c3))
                cases.append(({"a": dict(age=40, employment_income=16000, ni_class_3=c3)}, dict(would_claim_uc=uc, claims_all_entitled_benefits=True, uc_housing_costs_element=6000), dict(country=c, local_authority=la, savings=0, council_tax=1800)))
    o = run(year, cases, ["simulated_council_tax_reduction_benunit", "council_tax_reduction_tax_deduction"])
    show(f"ctr {year}", {str(l): (a, b) for l, a, b in zip(lab, *o.values())})

def test_pensioner_ctr_hb():
    cases = [({"a": dict(age=80, state_pension=13000, private_pension_income=3000, ni_class_3=c)}, W, dict(country=n, region=r, tenure_type="RENT_FROM_COUNCIL", rent=7800, council_tax=2000, savings=0)) for n, r in (("ENGLAND", "NORTH_WEST"), ("WALES", "WALES"), ("SCOTLAND", "SCOTLAND"), ("NORTHERN_IRELAND", "NORTHERN_IRELAND")) for c in (0, 907.4)]
    show("pensioner hb/ctr", run(2026, cases, V))
