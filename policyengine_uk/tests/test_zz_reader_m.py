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
        s["households"][f"h{i}"] = {"members": m, "country": {2015: nation}, "tenure_type": {2015: "RENT_FROM_COUNCIL"}, "rent": {2015: rent}, "council_tax": {2015: 1200}}
    return Simulation(situation=s)


def test_table():
    E, S, W, N = "ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"
    homes = {}
    for n in (E, S, W, N):
        homes[f"G1 {n[:3]} 81 trade 10000 + 72 pension 15000"] = (n, 14000, [{"age": 81, T: 10000}, {"age": 72, P: 15000}])
    homes["G1 at 77/72"] = (E, 14000, [{"age": 77, T: 10000}, {"age": 72, P: 15000}])
    homes["G2 81 trade 9700 + 72 pension 15000"] = (E, 14000, [{"age": 81, T: 9700}, {"age": 72, P: 15000}])
    homes["G3 81 trade 10500 + 72 pension 16000"] = (E, 14000, [{"age": 81, T: 10500}, {"age": 72, P: 16000}])
    homes["G4 81 trade 10000 + 72 trade 15000"] = (E, 14000, [{"age": 81, T: 10000}, {"age": 72, T: 15000}])
    homes["G5 81 trade 10000 + 72 rent 20000"] = (E, 6000, [{"age": 81, T: 10000}, {"age": 72, R: 20000}])
    homes["G5w 81 trade 10000 + 72 rent 20000"] = (W, 6000, [{"age": 81, T: 10000}, {"age": 72, R: 20000}])
    homes["G5 at 77/72"] = (E, 6000, [{"age": 77, T: 10000}, {"age": 72, R: 20000}])
    homes["G6 80 trade 6000 pension 4000 + 79 pension 15000"] = (E, 14000, [{"age": 80, T: 6000, P: 4000}, {"age": 79, P: 15000}])
    homes["G7 80 trade 10000 + 80 pension 15000"] = (E, 14000, [{"age": 80, T: 10000}, {"age": 80, P: 15000}])
    for age in (77, 81):
        homes[f"S1 {age} trade 12000 pension 15000"] = (E, 20000, [{"age": age, T: 12000, P: 15000}])
        homes[f"S2 {age} trade 3000 pension 15000"] = (E, 20000, [{"age": age, T: 3000, P: 15000}])
        homes[f"S3 {age} trade 6000 pension 15000 rent 9000"] = (E, 9000, [{"age": age, T: 6000, P: 15000}])
        homes[f"S4 {age} trade 11000 blind"] = (E, 9000, [{"age": age, T: 11000, BA: 2290}])
        for total in (27819, 27821):
            homes[f"S5 {age} trade 12000 total {total}"] = (E, 20000, [{"age": age, T: 12000, P: total - 12000}])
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
    # Drawn couples: one of 78 to 90 trades, a partner of 66 to 76 has a pension.
    r = Random(77)
    drawn = [(r.choice([E, S, W, N]), 16000, [{"age": r.randint(78, 90), T: r.randint(8500, 10660)}, {"age": r.randint(66, 76), P: r.randint(10700, 26000)}]) for _ in range(400)]
    s = sim(drawn)
    hbi = s.calculate("housing_benefit_applicable_income", 2015).tolist()
    ded = s.calculate("pension_credit_self_employment_deductions", 2015).tolist()
    hb = s.calculate("housing_benefit", 2015).tolist()
    el = s.calculate("makes_marriage_allowance_election", 2015).tolist()
    off = {True: [], False: []}
    offpc = []
    for i, (n, rent, (a, b)) in enumerate(drawn):
        gives = bool(el[2 * i])
        t = a[T]
        notional = 0.2 * max(0, t - 10600 + 1060 * gives)
        other = max(0, 0.2 * (b[P] - 10600) - 212 * gives)
        law = t + b[P] - notional - other - 520
        off[gives].append((round(hbi[i] - law, 2), t, b[P], n[:3], round(hb[i], 2)))
        offpc.append(round(ded[2 * i] - notional, 2))
    for g in off:
        x = off[g]
        w = [z for z in x if abs(z[0]) > 0.02]
        lines.append(f"~DRAW gives={g}: {len(x)} couples, HB income off the hand sum in {len(w)}, min {min([z[0] for z in x], default=0)} max {max([z[0] for z in x], default=0)} worst {sorted(x, key=lambda z: -abs(z[0]))[:2]}")
    lines.append(f"~DRAW PC deduction off in {sum(abs(z) > 0.02 for z in offpc)} of 400, min {min(offpc)} max {max(offpc)}")
    lines.append("~SUM HB " + str(round(sum(hb), 2)))
    pytest.fail("\n".join(lines), pytrace=False)
