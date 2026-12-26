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
            q = dict(would_claim_marriage_allowance="no" not in p, is_claimant_or_partner=True, **{k: v for k, v in p.items() if k != "no"})
            s["people"][n] = {k: {2015: v} for k, v in q.items()}
        s["people"][m[0]]["housing_benefit_reported"] = {2015: 1}
        s["people"][m[0]]["council_tax_benefit_reported"] = {2015: 1}
        s["benunits"][f"b{i}"] = {"members": m, "is_married": {2015: len(m) == 2}}
        s["households"][f"h{i}"] = {"members": m, "country": {2015: nation}, "tenure_type": {2015: "RENT_FROM_COUNCIL"}, "rent": {2015: rent}, "council_tax": {2015: 1200}}
    return Simulation(situation=s)


def test_table():
    E, S, W, N = "ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"
    homes = {}
    W1 = "employment_income"
    for n in (E, N):
        for age in (77, 79):
            homes[f"D1 {n[:3]} {age} nil + 72 trade 10660 pay 3000"] = (n, 6000, [{"age": age}, {"age": 72, T: 10660, W1: 3000}])
            homes[f"D2 {n[:3]} {age} nil + 72 trade 10660 pay 3000 no claim"] = (n, 6000, [{"age": age, "no": 1}, {"age": 72, T: 10660, W1: 3000, "no": 1}])
            homes[f"D3 {n[:3]} 72 nil + {age} trade 10660 pay 3000"] = (n, 6000, [{"age": 72}, {"age": age, T: 10660, W1: 3000}])
            homes[f"D4 {n[:3]} 72 nil + {age} trade 4500 pay 3000 pension 5000"] = (n, 6000, [{"age": 72}, {"age": age, T: 4500, W1: 3000, P: 5000}])
            homes[f"D5 {n[:3]} {age} trade 9000 pay 3000"] = (n, 6000, [{"age": age, T: 9000, W1: 3000}])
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
