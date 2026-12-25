"""Throwaway worker for a review: made-up homes only. Not for merging."""
import json, random, sys
import numpy as np

UNIT = ["pension_credit", "housing_benefit_applicable_income", "housing_benefit", "council_tax_benefit", "income_support"]
PERSON = ["personal_allowance", "income_tax", "makes_marriage_allowance_election", "pension_credit_self_employment_deductions",
          "council_tax_reduction_scotland_self_employment_deductions", "national_insurance"]
A = "gov.hmrc.income_tax.allowances.personal_allowance.born_before_6_april_1938.amount"

def draw(year, count, seed):
    r = random.Random(seed); people, units, homes, notes = {}, {}, {}, []
    y = str(year)
    for h in range(count):
        region, council = r.choice([("LONDON", "MERTON"), ("NORTH_WEST", "MANCHESTER"), ("SCOTLAND", "GLASGOW_CITY"), ("SCOTLAND", "FIFE"), ("WALES", "CARDIFF"), ("NORTHERN_IRELAND", "BELFAST")])
        members, note = [], council
        for f in range(r.choice([1, 1, 1, 2])):
            names = []; two = r.random() < .6
            for a in range(2 if two else 1):
                old = r.random() < .75
                p = {"age": r.choice([78, 80, 81, 85, 91]) if old else r.choice([45, 58, 62, 63, 64, 65, 66, 77])}
                if r.random() < .15:
                    p["age"] = 77; p["date_of_birth"] = r.choice([19380405, 19380406])
                k = r.random()
                if k < .45:
                    p["employment_income"] = r.choice([520, 5000, 9000, 10600, 10660, 14000, 27700, 27760, 27701.37])
                    if r.random() < .7: p["employment_income_tax_paid"] = min(p["employment_income"], r.choice([0, 6, 12, 600, 1880, 2800]))
                if k > .4 and r.random() < .55:
                    p["self_employment_income"] = r.choice([-3000, 0, 5964, 5965, 5966, 10600, 10630, 10660, 12000, 21000, 27760])
                p["private_pension_income"] = r.choice([0, 0, 3000, 10600, 10660, 13000, 17100, 27700, 27760])
                p["state_pension"] = r.choice([0, 6000]) if p["age"] >= 65 else 0
                if r.random() < .15: p["savings_interest_income"] = r.choice([400, 5000, 8000])
                if r.random() < .1: p["dividend_income"] = r.choice([500, 6000])
                if r.random() < .15: p["property_income"] = r.choice([800, 10600])
                if r.random() < .07: p["gift_aid"] = 96
                if r.random() < .07: p["blind_persons_allowance"] = 2290
                if r.random() < .1 and p["age"] < 75: p["personal_pension_contributions"] = 1000
                p["weekly_hours"] = 10
                p["would_claim_marriage_allowance"] = True
                n = f"h{h}f{f}p{a}"; names.append(n); people[n] = {q: {y: v} for q, v in p.items()}
                note += " | " + " ".join(f"{q[:8]}={v}" for q, v in p.items() if v and q not in ("weekly_hours", "would_claim_marriage_allowance"))
            if r.random() < .15:
                n = f"h{h}f{f}k"; names.append(n); people[n] = {"age": {y: 9}}; note += " | child"
            note += " //"
            pc = r.random() < .4
            units[f"h{h}f{f}"] = {"members": names, "is_married": {y: two}, "would_claim_uc": {y: False}, "would_claim_pc": {y: pc}, "would_claim_housing_benefit": {y: True}, "housing_benefit_eligible": {y: True}, "housing_benefit_eligible_rent": {y: 9000}}
            members += names
        homes[f"h{h}"] = {"members": members, "region": {y: region}, "local_authority": {y: council}, "council_tax": {y: 2000}, "council_tax_reduction_maximum_eligible_liability": {y: 2000}}
        notes.append(note)
    return dict(people=people, benunits=units, households=homes), notes

def results(sit, year, reform=None):
    from policyengine_uk import Simulation
    s = Simulation(situation=sit, reform=reform) if reform else Simulation(situation=sit)
    n = len(sit["households"]); out = {}
    uh = np.array([int(k[1:].split("f")[0]) for k in sit["benunits"]]); ph = np.array([int(k[1:].split("f")[0]) for k in sit["people"]])
    for v in UNIT: out[v] = np.bincount(uh, s.calculate(v, year).astype(float), n)
    for v in PERSON: out[v] = np.bincount(ph, s.calculate(v, year).astype(float), n)
    out["household_net_income"] = s.calculate("household_net_income", year).astype(float)
    return {k: [round(x, 3) for x in v.tolist()] for k, v in out.items()}

def main(out, reformable):
    import policyengine_uk
    data = {"where": policyengine_uk.__file__}
    for seed in (1, 2, 3):
        sit, _ = draw(2015, 250, seed); data[f"2015|{seed}"] = results(sit, 2015)
        if reformable: data[f"2015|{seed}|0"] = results(sit, 2015, {A: {"2015": 0}})
    for year in (2016, 2019, 2023, 2026):
        sit, _ = draw(year, 60, year); data[f"{year}"] = results({k: {a: {c: d for c, d in b.items() if c != "date_of_birth"} for a, b in v.items()} for k, v in sit.items()}, year)
    json.dump(data, open(out, "w"))

if __name__ == "__main__": main(sys.argv[1], sys.argv[2] == "1")
