import base64, json, random, zlib
import pytest
from policyengine_uk import Simulation

NATIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
EDGE = [0, 0, 0, 1, 100, 519, 520, 521, 1000, 1039, 1040, 1041, 2600, 5000, -50]
BEN = ["iidb_reported", "sda_reported", "maternity_allowance_reported", "afcs_reported",
       "war_widows_pension_reported", "widowed_parents_allowance_reported"]


def draw(year, n, seed=7):
    r = random.Random(seed * 10000 + year)
    people, fams, homes = {}, {}, {}
    for h in range(n):
        mem = []
        for f in range(2 if r.random() < 0.25 else 1):
            fid = f"f{h}_{f}"
            fm = []
            kind = r.choice(["lone", "carer", "couple", "couple_kids", "mixed"])
            ads = 1 if kind in ("lone", "carer") else 2
            for a in range(ads):
                p = {"age": r.choice([19, 24, 25, 33, 45, 58]), "is_claimant_or_partner": True,
                     "care_hours": 35 if (kind != "lone" and a == 0) or r.random() < .1 else 0,
                     "would_claim_carers_allowance": r.random() < .5,
                     "income_support_reported": 3000 if a == 0 else 0,
                     "employment_income": r.choice([0, 0, 0, 900, 2500]),
                     "hours_worked": 0,
                     "private_pension_income": r.choice([0, 0, 0, 400, 3000]),
                     "spousal_maintenance_income": r.choice([0, 0, 0, 700]),
                     "war_widows_supplementary_pension": 0,
                     "is_disabled_for_benefits": r.random() < .15,
                     "is_parent": kind in ("lone", "couple_kids")}
                if kind == "mixed" and a == 1:
                    p["age"] = 70
                for b in BEN:
                    p[b] = r.choice(EDGE) if r.random() < .4 else 0
                fm.append(p)
            if kind in ("lone", "couple_kids") or r.random() < .1:
                for c in range(r.choice([1, 2])):
                    k = {"age": r.choice([1, 3, 5, 9, 17]) if c else 3, "is_claimant_or_partner": False,
                         "care_hours": 0, "would_claim_carers_allowance": False, "income_support_reported": 0,
                         "employment_income": 0, "hours_worked": 0, "private_pension_income": 0,
                         "spousal_maintenance_income": 0, "war_widows_supplementary_pension": 0,
                         "is_disabled_for_benefits": False, "is_parent": False}
                    for b in BEN:
                        k[b] = r.choice(EDGE) if r.random() < .1 else 0
                    fm.append(k)
            names = []
            for i, p in enumerate(fm):
                nm = f"p{h}_{f}_{i}"
                people[nm] = {k: {year: v} for k, v in p.items()}
                names.append(nm)
            fams[fid] = {"members": names, "would_claim_IS": {year: True}, "would_claim_uc": {year: False},
                         "would_claim_housing_benefit": {year: True}, "would_claim_pc": {year: False}}
            mem += names
        reg = r.choice(NATIONS)
        homes[f"h{h}"] = {"members": mem, "region": {year: reg}, "rent": {year: r.choice([0, 4000, 9000])},
                          "tenure_type": {year: "RENT_FROM_COUNCIL"}, "council_tax": {year: 1200}}
    return {"people": people, "benunits": fams, "households": homes}


def strip(sit, tbs):
    for p in sit["people"].values():
        if "war_widows_supplementary_pension" not in tbs:
            p.pop("war_widows_supplementary_pension", None)
    return sit


def test_dump():
    from policyengine_uk.system import system
    known = system.variables
    out = {}
    for year in list(range(2014, 2027)):
        s = strip(draw(year, 90), known)
        try:
            sim = Simulation(situation=s)
            out[year] = [[round(float(x) * 100) for x in sim.calculate(v, year)] for v in (
                "income_support_applicable_income", "income_support_applicable_amount", "income_support",
                "housing_benefit", "household_net_income")]
        except Exception as e:
            out[year] = repr(e)[:150]
    t = base64.b85encode(zlib.compress(json.dumps(out, separators=(",", ":")).encode(), 9)).decode()
    print("LEN", len(t))
    for i in range(0, len(t), 385):
        print("~" + t[i:i + 385])
    print("~END")
    pytest.fail("table")
