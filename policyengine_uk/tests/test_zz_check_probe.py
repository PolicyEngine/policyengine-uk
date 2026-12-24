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
@pytest.mark.parametrize("year", [2023, 2024, 2025, 2026])
def test_ctr_low_pay(year):
    cases = []; lab = []
    for uc in (False, True):
        for la, c in (("MERTON", "ENGLAND"), ("NEWHAM", "ENGLAND"), ("KINGSTON_UPON_THAMES", "ENGLAND"), ("WESTMINSTER", "ENGLAND"), ("OXFORD", "ENGLAND"), ("CARDIFF", "WALES"), ("GLASGOW_CITY", "SCOTLAND")):
            for pay in ((8000, 27800) if la == "OXFORD" else (8000,)):
                for c3 in (0, 907.4):
                    lab.append((la[:6], uc, pay, c3))
                    cases.append(({"a": dict(age=40, employment_income=pay, ni_class_3=c3)}, dict(would_claim_uc=uc, claims_all_entitled_benefits=True, uc_housing_costs_element=6000), dict(country=c, local_authority=la, savings=0, council_tax=1800)))
    o = run(year, cases, ["simulated_council_tax_reduction_benunit"])["simulated_council_tax_reduction_benunit"]
    show(f"ctr low pay {year}", {"moved by class3": [(l, o[i - 1], o[i]) for i, l in enumerate(lab) if i % 2 and abs(o[i] - o[i - 1]) > .005], "all0": [(l[:3], x) for l, x in zip(lab, o)][::2]})

def test_trader():
    cs = [({"a": dict(age=40, self_employment_income=9000, ni_class_3=c)}, dict(would_claim_uc=False, claims_all_entitled_benefits=True), dict(country="ENGLAND", local_authority=la, savings=0, council_tax=1800)) for la in ("MERTON", "KINGSTON_UPON_THAMES") for c in (0, 907.4)]
    show("trader 2024", run(2024, cs, ["simulated_council_tax_reduction_benunit"]))

def test_rounding():
    # one pensioner; income around the guarantee by pence, and a reform of the guarantee
    W = dict(would_claim_uc=False, would_claim_pc=True, claims_all_entitled_benefits=True)
    g = 238.0 * 52
    cs = [({"a": dict(age=70, state_pension=round(g + d, 2))}, W, dict(savings=0)) for d in (-1, -.05, -.01, 0, .01, .05)]
    v = ["guarantee_credit", "is_guarantee_credit_eligible", "in_receipt_of_guarantee_credit", "pension_credit"]
    show("GC pence 2026", {**run(2026, cs, v), "reform": run(2026, cs, v, {"gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.SINGLE": {"2026": 238.01}})})
W = dict(would_claim_uc=False, would_claim_pc=True, claims_all_entitled_benefits=True)
V = ["pension_credit_income", "guarantee_credit", "in_receipt_of_guarantee_credit", "savings_credit", "pension_credit", "housing_benefit", "simulated_council_tax_reduction_benunit"]

def couple(c3):
    return ({"c": dict(age=75, state_pension=2519.59, pension_credit_reported=100, would_claim_marriage_allowance=False),
             "p": dict(age=62, self_employment_income=13310.86, would_claim_marriage_allowance=False, ni_class_3=c3)}, W,
            dict(country="WALES", region="WALES", tenure_type="RENT_FROM_COUNCIL", rent=7800, council_tax=2000, savings=20000))

def test_reviewer():
    show("couple 2023 c3=0, c3=907.4", run(2023, [couple(0), couple(907.4)], V))

