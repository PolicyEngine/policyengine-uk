import hashlib
import numpy as np, pytest
from policyengine_uk import Simulation
V = ["uc_unearned_income","uc_income_reduction","universal_credit_pre_benefit_cap","uc_benefit_cap_reduction","uc_benefit_cap_reduction_after_floor","uc_deductions","universal_credit","benefit_cap_reduction","forgoes_universal_credit_for_tax_free_childcare","tax_free_childcare","council_tax_reduction_tax_deduction","council_tax_reduction_applicable_income","council_tax_reduction_working_age_applicable_income","council_tax_reduction_relevant_universal_credit_payments","council_tax_reduction_universal_credit_award","simulated_council_tax_reduction_benunit","oxford_council_tax_reduction","housing_benefit","pension_credit","scottish_child_payment","household_net_income","household_tax","household_benefits"]
PL = [("ENGLAND","LONDON",None),("ENGLAND","SOUTH_EAST","OXFORD"),("ENGLAND","LONDON","MERTON"),("ENGLAND","LONDON","NEWHAM"),("ENGLAND","LONDON","WESTMINSTER"),("ENGLAND","LONDON","KINGSTON_UPON_THAMES"),("SCOTLAND","SCOTLAND",None),("WALES","WALES",None),("NORTHERN_IRELAND","NORTHERN_IRELAND",None)]
ENT = [None,None,None,"uc_unearned_income","uc_income_reduction","universal_credit_pre_benefit_cap","universal_credit"]
def build(year, entry):
    r = np.random.default_rng(year * 10 + ENT.index(entry) if entry else year * 10); P, B, H = {}, {}, {}
    for i in range(180):
        c, g, la = PL[i % 9]; m = []
        old = int(r.integers(20, 78))
        for j in range(int(r.integers(1, 3))):
            n = f"a{i}_{j}"; m.append(n)
            P[n] = dict(age=old - int(r.integers(0, 12)) if j else old, employment_income=float(r.choice([0, 0, 7000.4, 15000, 28000, 41000])), self_employment_income=float(r.choice([0, 0, 0, 8000])), spousal_maintenance_income=float(r.choice([0, 0, 3000.55])), private_pension_income=float(r.choice([0, 0, 4100.1])), childcare_expenses=0)
            if i % 7 == 0: P[n]["employment_income_tax_paid"] = 150.0
        for j in range(int(r.integers(0, 4))):
            n = f"k{i}_{j}"; m.append(n); P[n] = dict(age=int(r.integers(0, 17)), childcare_expenses=float(r.choice([0, 0, 3000])))
        B[f"b{i}"] = dict(would_claim_uc=bool(i % 11), claims_all_entitled_benefits=True, uc_housing_costs_element=float(r.choice([0, 5000.21, 12000, 22000])), uc_deduction_rate=float(r.choice([0, 0, .1, .25])))
        if entry: B[f"b{i}"][entry] = float(r.choice([0, 900.5, 6000]))
        h = dict(country=c, region=g, council_tax=1800.0, savings=float(r.choice([0, 0, 9000])))
        if la: h["local_authority"] = la
        H[f"h{i}"] = h
        for G in (B[f"b{i}"], H[f"h{i}"]): G["_m"] = m
    wrap = lambda d: {("members" if k == "_m" else k): (v if k == "_m" else {year: v}) for k, v in d.items()}
    return Simulation(situation={"people": {k: wrap(v) for k, v in P.items()}, "benunits": {k: wrap(v) for k, v in B.items()}, "households": {k: wrap(v) for k, v in H.items()}})
@pytest.mark.parametrize("year,entry", [(y, None) for y in (2015, 2020, 2022, 2025, 2026, 2028)] + [(2026, e) for e in ENT[3:]])
def test_digest(year, entry):
    s = build(year, entry); out = []
    for v in V:
        a = np.asarray(s.calculate(v, year)); out.append(hashlib.sha256(a.tobytes()).hexdigest()[:6])
    a = np.asarray(s.calculate("universal_credit", year)); o = np.asarray(s.calculate("oxford_council_tax_reduction", year))
    pytest.fail(f"DIGEST {year} {entry} uc>0 {(a > 0).sum()} ox>0 {(o > 0).sum()} " + " ".join(out))
