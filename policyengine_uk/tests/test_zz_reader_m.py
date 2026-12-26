"""Throwaway table of made-up homes. Not for merging."""

from random import Random

import pytest

from policyengine_uk import Simulation

T, P, R = "self_employment_income", "private_pension_income", "property_income"
BA = "blind_persons_allowance"
BEN = ["housing_benefit_applicable_income", "pension_credit_income", "council_tax_reduction_tax_deduction", "housing_benefit", "pension_credit"]
IND = ["makes_marriage_allowance_election", "income_tax", "personal_allowance", "pension_credit_self_employment_deductions", "council_tax_reduction_scotland_self_employment_deductions"]


def sim(homes):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (nation, rent, fam) in enumerate(homes):
        m = [f"p{i}_{j}" for j in range(len(fam))]
        for n, p in zip(m, fam):
            q = dict(would_claim_marriage_allowance=True, is_claimant_or_partner=True, **p)
            s["people"][n] = {k: {2015: v} for k, v in q.items()}
        s["people"][m[0]]["housing_benefit_reported"] = {2015: 1}
        s["people"][m[0]]["council_tax_benefit_reported"] = {2015: 1}
        s["benunits"][f"b{i}"] = {"members": m, "is_married": {2015: len(m) == 2}}
        s["households"][f"h{i}"] = {"members": m, "country": {2015: nation}, "tenure_type": {2015: "RENT_FROM_COUNCIL"}, "rent": {2015: rent}, "council_tax": {2015: 4500}}
    return Simulation(situation=s)


def test_table():
    E, S, W, N = "ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"
    homes = {}
    for n in (E, S, W):
        for age in (77, 81):
            homes[f"C1 {n[:3]} {age} pension 11000 trade 17000"] = (n, 14000, [{"age": age, P: 11000, T: 17000}])
            homes[f"C2 {n[:3]} {age} pension 11000 trade 16000"] = (n, 14000, [{"age": age, P: 11000, T: 16000}])
            homes[f"C3 {n[:3]} {age} pension 11000 pay 17000"] = (n, 14000, [{"age": age, P: 11000, "employment_income": 17000}])
            homes[f"C4 {n[:3]} {age} pension 28000"] = (n, 14000, [{"age": age, P: 28000}])
            homes[f"C5 {n[:3]} {age} trade 10500 + 72 rent 20000"] = (n, 14000, [{"age": age, T: 10500}, {"age": 72, R: 20000}])
            homes[f"C6 {n[:3]} {age} trade 10600 + 72 pension 14000"] = (n, 14000, [{"age": age, T: 10600}, {"age": 72, P: 14000}])
    v = Simulation
    s = sim(list(homes.values()))
    got = {k: s.calculate(k, 2015).tolist() for k in BEN + IND}
    net = s.calculate("household_net_income", 2015).tolist()
    ctr = s.calculate("council_tax_reduction", 2015).tolist() if "council_tax_reduction" in s.tax_benefit_system.variables else net
    lines, p = ["TABLE hbinc pcinc ctrded hb pc ctr net | elect tax pa pcded scded"], 0
    for i, (k, h) in enumerate(homes.items()):
        m = len(h[2])
        lines.append(f"~{k} : " + " ".join(f"{got[b][i]:.2f}" for b in BEN) + f" {ctr[i]:.2f} {net[i]:.2f} | " + " ; ".join(" ".join(f"{float(got[b][p + j]):.2f}" for b in IND) for j in range(m)))
        p += m
    pytest.fail("\n".join(lines), pytrace=False)
