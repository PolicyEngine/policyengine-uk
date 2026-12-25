"""Throwaway worker for a review: made-up homes only. Not for merging."""
import json, random, sys
import numpy as np

UNIT = ["council_tax_reduction_premiums", "council_tax_reduction_applicable_amount", "council_tax_reduction", "housing_benefit", "pension_credit",
        "pension_age_severe_disability_premium", "housing_benefit_severe_disability_premium"]
PERSON = ["attendance_allowance"]
AA = "would_receive_aa_or_dla_care_but_for_hospital_stay"
PIP = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
CARER = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
FIRST = "disability_benefit_first_awarded_during_hospital_stay"
YEARS = [2015, 2016, 2018, 2021, 2023, 2024, 2025, 2026]

def draw(year, count, seed):
    r = random.Random(seed); y = str(year); people, units, homes, notes = {}, {}, {}, []
    for h in range(count):
        c, region = r.choice([("ENGLAND", "SOUTH_EAST"), ("SCOTLAND", "SCOTLAND"), ("WALES", "WALES"), ("NORTHERN_IRELAND", "NORTHERN_IRELAND")] + [("ENGLAND", "SOUTH_EAST"), ("SCOTLAND", "SCOTLAND"), ("WALES", "WALES")])
        fams = [[], []]
        pension = r.choice([0, 9000, 11000, 14000, 18000]); wa = r.random() < .15
        for a in range(2):
            p = {"age": r.choice([40, 58]) if wa else r.choice([60, 64, 65, 66, 67, 70, 73, 78, 80, 84])}
            if a == 0 and not wa: p["age"] = max(p["age"], 67)
            k = r.random()
            if k < .45: p["aa_category"] = r.choice(["LOWER", "HIGHER"])
            if .35 < k < .55: p["pip_dl_category"] = "STANDARD"
            if .55 < k < .65: p["dla_sc_category"] = "HIGHER"
            if .62 < k < .72 and year >= 2022 and c != "NORTHERN_IRELAND": p["adp_daily_living"] = 5000
            if r.random() < .4: p[r.choice([AA, PIP])] = True
            if r.random() < .15: p[CARER] = True
            if r.random() < .2: p[FIRST] = True
            if r.random() < .08: p["is_blind"] = True
            p["state_pension"] = pension if p["age"] >= 66 else 0
            if r.random() < .1: p["receives_carers_allowance"] = True
            fams[0].append(p)
        for a in range(r.choice([0, 0, 0, 1, 1, 2])):
            p = {"age": r.choice([19, 45, 70])}; k = r.random()
            if k < .4: p["aa_category"] = "HIGHER"
            if .3 < k < .5: p["pip_dl_category"] = "ENHANCED"
            if .45 < k < .65 and year >= 2022 and c != "NORTHERN_IRELAND": p["adp_daily_living"] = 3800
            if .65 < k < .75: p[r.choice([AA, PIP])] = True
            if .75 < k < .85: p["is_blind"] = True
            if r.random() < .15: p[r.choice(["receives_carers_allowance", "receives_carer_support_payment"])] = True
            fams[1].append(p)
        members = []
        for f, fam in enumerate(fams):
            if not fam: continue
            groups = [fam] if f == 0 else [[q] for q in fam]
            for j, grp in enumerate(groups):
                ns = []
                for i, p in enumerate(grp):
                    n = f"h{h}f{f}g{j}p{i}"; ns.append(n); people[n] = {q: {y: v} for q, v in p.items()}
                units[f"h{h}f{f}g{j}"] = {"members": ns, "would_claim_uc": {y: False}, "is_married": {y: f == 0}}
                members += ns
        rent = r.choice([0, 0, 7000])
        homes[f"h{h}"] = {"members": members, "region": {y: region}, "country": {y: c}, "council_tax": {y: 2000}, "savings": {y: 0}, "rent": {y: rent}, "tenure_type": {y: "RENT_FROM_COUNCIL" if rent else "OWNED_OUTRIGHT"}}
        notes.append((c, fams, rent))
    return dict(people=people, benunits=units, households=homes), notes

def results(sit, year):
    from policyengine_uk import Simulation
    from policyengine_uk.system import system
    known = system.variables
    sit["people"] = {k: {a: b for a, b in v.items() if a in known} for k, v in sit["people"].items()}
    s = Simulation(situation=sit); n = len(sit["households"]); out = {}
    uh = np.array([int(k[1:].split("f")[0]) for k in sit["benunits"]]); first = np.array(["f0" in k for k in sit["benunits"]])
    ph = np.array([int(k[1:].split("f")[0]) for k in sit["people"]])
    for v in UNIT:
        x = s.calculate(v, year).astype(float)
        if len(x) == n: out[v] = x; continue
        out[v] = np.bincount(uh, x * first, n); out["other " + v] = np.bincount(uh, x * ~first, n)
    for v in PERSON: out[v] = np.bincount(ph, s.calculate(v, year).astype(float), n)
    out["household_net_income"] = s.calculate("household_net_income", year).astype(float)
    return {k: [round(x, 2) for x in v.tolist()] for k, v in out.items()}

def main(out, _):
    import policyengine_uk
    data = {"where": policyengine_uk.__file__}
    for year in YEARS:
        for seed in (1, 2): data[f"{year}|{seed}"] = results(draw(year, 150, year * 10 + seed)[0], year)
    json.dump(data, open(out, "w"))

if __name__ == "__main__": main(sys.argv[1], sys.argv[2])
