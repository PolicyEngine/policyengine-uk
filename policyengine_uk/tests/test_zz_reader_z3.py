"""Throwaway table for a review: not for merging."""
import base64, hashlib, json, random, zlib
import numpy as np
import pytest
from policyengine_uk import CountryTaxBenefitSystem, Simulation

V = CountryTaxBenefitSystem().variables
B = ["universal_credit_pre_benefit_cap", "universal_credit", "uc_maximum_amount", "uc_work_allowance", "uc_unearned_income",
     "uc_benefit_cap", "uc_benefit_cap_welfare_benefits", "uc_childcare_element", "is_uc_benefit_cap_exempt", "is_uc_eligible",
     "uc_earned_income_before_work_allowance", "forgoes_universal_credit_for_tax_free_childcare", "council_tax_reduction", "claims_universal_credit"]
P = ["uc_individual_earned_income_before_mif", "uc_individual_earned_income", "uc_minimum_income_floor", "uc_mif_applies", "tax_free_childcare", "is_uc_assessed_claimant"]
H = ["household_net_income", "council_tax_reduction", "household_benefits", "household_tax"]


def sim(year, homes, reform=None):
    pe, be, hh = {}, {}, {}
    for h, home in enumerate(homes):
        hm = []
        for f, (fam, ben) in enumerate(home["f"]):
            ns = [f"p{h}_{f}_{i}" for i in range(len(fam))]
            for n, p in zip(ns, fam):
                pe[n] = {k: {year: v} for k, v in p.items()}
            be[f"b{h}_{f}"] = {"members": ns, **{k: {year: v} for k, v in ben.items()}}
            hm += ns
        hh[f"h{h}"] = {"members": hm, **{k: {year: v} for k, v in home["h"].items()}}
    s = {"people": pe, "benunits": be, "households": hh}
    return Simulation(situation=s, reform=reform) if reform else Simulation(situation=s)


def adult(r, se):
    d = dict(age=r.choice([18, 19, 22, 24, 25, 27, 33, 40, 48, 59, 64, 67]), hours_worked=52.0 * r.choice([0, 10, 16, 30, 35, 40, 48]),
             employment_income=0.0, self_employment_income=0.0, uc_is_in_startup_period=False, childcare_expenses=0.0, private_pension_income=0.0,
             personal_pension_contributions=0.0, uc_limited_capability_for_WRA=False, savings_interest_income=0.0)
    if se:
        d["self_employment_income"] = float(r.choice([-3000, 0, 1, 500, 2000, 4000, 7000, 9500, 12000, 13400, 15000, 16500, 18000, 26000]))
        d["uc_is_in_startup_period"] = r.random() < 0.1
        d["employment_income"] = float(r.choice([0, 0, 0, 1500, 6000]))
    elif r.random() < 0.6:
        d["employment_income"] = float(r.choice([0, 3000, 8000, 14000, 21000, 34000]))
    if r.random() < 0.1:
        d["private_pension_income"] = float(r.choice([600, 3600]))
    if r.random() < 0.1:
        d["personal_pension_contributions"] = float(r.choice([400, 1800]))
    d["uc_limited_capability_for_WRA"] = r.random() < 0.07
    return d


def draw(r, n):
    out = []
    for _ in range(n):
        fams = []
        for f in range(2 if r.random() < 0.2 else 1):
            fam = [adult(r, r.random() < 0.85)]
            if r.random() < 0.45:
                fam.append(adult(r, r.random() < 0.5))
            for _k in range(r.choice([0, 0, 0, 1, 2, 3, 5])):
                c = dict(age=r.choice([0, 1, 2, 3, 4, 7, 11, 15]), hours_worked=0.0, employment_income=0.0, self_employment_income=0.0,
                         uc_is_in_startup_period=False, childcare_expenses=0.0, private_pension_income=0.0, personal_pension_contributions=0.0,
                         uc_limited_capability_for_WRA=False, savings_interest_income=0.0)
                if r.random() < 0.3:
                    c["childcare_expenses"] = float(r.choice([1200, 5000, 9000]))
                fam.append(c)
            fams.append((fam, dict(would_claim_uc=r.random() < 0.93)))
        ten = r.choice(["RENT_PRIVATELY", "RENT_PRIVATELY", "RENT_FROM_COUNCIL", "OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE"])
        reg, la = r.choice([("LONDON", "CAMDEN"), ("NORTH_EAST", "GATESHEAD"), ("WALES", "CARDIFF"), ("WALES", "SWANSEA"), ("SCOTLAND", "FIFE"), ("SCOTLAND", "GLASGOW_CITY"), ("NORTHERN_IRELAND", "BELFAST"), ("LONDON", "MERTON"), ("LONDON", "NEWHAM"), ("LONDON", "WESTMINSTER"), ("LONDON", "KINGSTON_UPON_THAMES"), ("SOUTH_EAST", "OXFORD")])
        out.append(dict(f=fams, h=dict(region=reg, local_authority=la, tenure_type=ten, rent=float(r.choice([4000, 8000, 14000, 26000])) if "RENT" in ten else 0.0,
                                       council_tax=0.0 if reg == "NORTHERN_IRELAND" else float(r.choice([900, 1400, 2200])),
                                       savings=float(r.choice([0, 0, 0, 5999, 6000, 9000, 16000, 16001])))))
    return out


def one(**k):
    b = dict(age=40, hours_worked=1820.0, employment_income=0.0, self_employment_income=0.0, uc_is_in_startup_period=False, childcare_expenses=0.0,
             private_pension_income=0.0, personal_pension_contributions=0.0, uc_limited_capability_for_WRA=False, savings_interest_income=0.0)
    return {**b, **k}


def home(fam, reg="NORTH_EAST", la="GATESHEAD", ten="OWNED_OUTRIGHT", rent=0.0, ct=1400.0, sav=0.0, **b):
    return dict(f=[(fam, dict(would_claim_uc=True, **b))], h=dict(region=reg, local_authority=la, tenure_type=ten, rent=rent, council_tax=ct, savings=sav))


kid = lambda a, c=0.0: one(age=a, hours_worked=0.0, childcare_expenses=c)
S = "self_employment_income"
PLACES = [("WALES", "CARDIFF"), ("SCOTLAND", "FIFE"), ("LONDON", "MERTON"), ("LONDON", "NEWHAM"), ("LONDON", "WESTMINSTER"), ("LONDON", "KINGSTON_UPON_THAMES"), ("SOUTH_EAST", "OXFORD"), ("NORTHERN_IRELAND", "BELFAST")]
FIX = [x for reg, la in PLACES for x in (
    home([one(**{S: 2000.0})], reg, la), home([one(**{S: 2000.0}), one(employment_income=3000.0)], reg, la),
    home([one(**{S: 8000.0}), one(age=38), kid(5), kid(9)], reg, la), home([one(**{S: 6000.0}), kid(4), kid(6)], reg, la, "RENT_PRIVATELY", 6000.0))]
ENT = [
    home([one(uc_individual_earned_income=6000.0)], ct=0.0), home([one(**{S: 2000.0}), one(uc_individual_earned_income=6000.0)], ct=0.0),
    home([one(**{S: 2000.0})], ct=0.0, uc_earned_income=3000.0), home([one(**{S: 2000.0})], ct=0.0, uc_earned_income_before_work_allowance=3000.0),
    home([one(**{S: 2000.0}, uc_minimum_income_floor=9000.0)], ct=0.0), home([one(**{S: 2000.0}, uc_individual_earned_income=9000.0)], ct=0.0),
    home([one(**{S: 2000.0}, uc_mif_applies=False)], ct=0.0)]


def get(s, v, y):
    return np.asarray(s.calculate(v, y), float)


def pack(o):
    return [round(float(x), 2) for x in o]


def test_table():
    import copy
    out = {}
    homes = FIX + draw(random.Random(77), 200)
    start = copy.deepcopy(homes)
    for h in start:
        for fam, _b in h["f"]:
            for p in fam:
                p["uc_is_in_startup_period"] = True
    for y in (2020, 2021):
        s = sim(y, homes)
        out[y] = {**{"b_" + v: pack(get(s, v, y)) for v in B if v != "council_tax_reduction"}, **{"p_" + v: pack(get(s, v, y)) for v in P}, **{"h_" + v: pack(np.asarray(s.calculate(v, y, map_to="household"), float)) for v in H}}
        s = sim(y, start)
        out[f"E{y}"] = {**{"b_" + v: pack(get(s, v, y)) for v in B[:2]}, **{"h_" + v: pack(np.asarray(s.calculate(v, y, map_to="household"), float)) for v in H[:2]}}
    e = {}
    for i, h in enumerate(ENT):
        for y in (2019, 2020, 2021):
            s = sim(y, [h])
            e[f"{i}-{y}"] = [round(float(get(s, v, y).sum()), 2) for v in ("universal_credit", "uc_earned_income", "uc_income_reduction")]
    out["entered"] = e
    d = {}
    for y in (2015, 2017, 2018, 2019, 2022, 2023, 2024, 2026, 2030):
        s = sim(y, homes)
        d[y] = [hashlib.md5(np.round(get(s, v, y), 2).tobytes()).hexdigest()[:8] for v in B + P + H]
    out["other"] = d
    z = base64.b64encode(zlib.compress(json.dumps(out, separators=(",", ":")).encode(), 9)).decode()
    ls = [f"ZZ{i:03d} {z[k:k+385]}" for i, k in enumerate(range(0, len(z), 385))]
    pytest.fail("\n".join([f"N {len(ls)}"] + ls), pytrace=False)
