import json, random, sys
from datetime import date
import numpy as np
from policyengine_uk import Simulation

out, years, tree = sys.argv[1], [int(y) for y in sys.argv[2].split(",")], sys.argv[3]
Q = "tax_free_childcare_eligible_declaration_periods"
P = ["tax_free_childcare", "tax_free_childcare_without_universal_credit", "tax_free_childcare_child_share_of_year", "childcare_grant", "dla", "pip", "armed_forces_independence_payment", "child_disability_payment", "adult_disability_payment"]
B = ["tax_free_childcare_eligible", "tax_free_childcare_eligible_without_universal_credit", "forgoes_universal_credit_for_tax_free_childcare", "universal_credit", "uc_maximum_amount", "uc_income_reduction", "housing_benefit", "council_tax_benefit"]
HH = ["household_net_income", "household_tax", "household_benefits", "gov_spending"]
SPAN = "2015-01-01.2035-12-31"
C = "gov.hmrc.tax_free_childcare."
REFORM = {C + "contribution.rate": {SPAN: 0.3}, C + "contribution.standard_child": {SPAN: 3000}, C + "contribution.disabled_child": {SPAN: 5000}, C + "age.standard": {SPAN: 13}}


def draw(year, n=50):
    r = random.Random(990000 + year)
    homes = []
    for h in range(n):
        region = r.choice(["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_WEST", "SOUTH_EAST"])
        units = []
        for u in range(2 if r.random() < 0.2 else 1):
            couple = r.random() < 0.45
            student = r.random() < 0.12
            top = 45000 if couple else 72000
            adults = []
            for a in range(2 if couple else 1):
                pay = r.choice([0, 9000, 14000, round(r.uniform(12000, top)), round(r.uniform(12000, top)), round(r.uniform(25000, top)), 99_999.5 if r.random() < .2 else 30000])
                x = dict(age=r.randint(22, 55), employment_income=pay, hours_worked=1800 if pay else 0, is_parent=True, is_claimant_or_partner=True)
                if r.random() < 0.15: x["self_employment_income"] = r.choice([-4000, 0, 3000, 12000])
                if r.random() < 0.2: x["savings_interest_income"] = r.choice([0, 600, 2500])
                if r.random() < 0.08: x["pip_dl_category"] = "STANDARD"
                if student and a == 0: x.update(current_education="TERTIARY", childcare_grant_full_time_student=True)
                adults.append(x)
            kids = []
            for k in range(r.choice([1, 1, 2, 2, 3])):
                age = r.choice([0, 2, 4, 7, 9, 10, 11, 11, 12, 13, 14, 15, 16, 16])
                month, day = r.choice([(r.randint(1, 12), r.randint(1, 28)), (8, 31), (9, 1), (4, 6), (4, 5)])
                by = year - age - (0 if (month, day) <= (10, 6) else 1)
                x = dict(age=age, date_of_birth=int(date(by, month, day).strftime("%Y%m%d")), is_parent=False, is_claimant_or_partner=False,
                         childcare_expenses=r.choice([0, -500, 1200, 3650, 6000, 10000, 10001, 14000, 20000, 26000]))
                kind = r.choice(["none"] * 4 + ["dla_sc", "dla_m", "flag", "blind", "afip", "pip", "cdp"])
                if kind == "dla_sc": x["dla_sc_category"] = r.choice(["LOWER", "MIDDLE", "HIGHER"])
                if kind == "dla_m": x["dla_m_category"] = "LOWER"
                if kind == "flag": x["is_disabled_for_benefits"] = True
                if kind == "blind": x["is_blind"] = True
                if kind == "afip" : x["armed_forces_independence_payment"] = 9000
                if kind == "pip" and age >= 16: x["pip_m_category"] = "STANDARD"
                if kind == "cdp" and region == "SCOTLAND": x["cdp_care_category"] = "MIDDLE"
                kids.append(x)
            units.append(dict(people=adults + kids, q=r.choice([0, 1, 1, 2, 2, 3, 4, 7, -1]), student=student, couple=couple))
        homes.append(dict(region=region, rent=r.choice([0, 6000, 12000, 18000, 26000]), units=units))
    return homes


def run(year, homes, mode, reform=None, **claims):
    pe, bu, hh = {}, {}, {}
    for h, home in enumerate(homes):
        every = []
        for u, unit in enumerate(home["units"]):
            names = [f"p{h}_{u}_{i}" for i in range(len(unit["people"]))]
            for n, p in zip(names, unit["people"]): pe[n] = {k: {year: v} for k, v in p.items()}
            b = dict(members=names, is_married={year: unit["couple"]}, would_claim_uc={year: claims.get("uc", True)}, would_claim_tfc={year: claims.get("tfc", True)})
            if mode == "entered" or (mode == "one" and u == 0 and h % 2 == 0): b[Q] = {year: unit["q"]}
            if mode == "earlier": b[Q] = {year - 1: unit["q"]}
            bu[f"b{h}_{u}"] = b
            every += names
        hh[f"h{h}"] = dict(members=every, region={year: home["region"]}, rent={year: home["rent"]}, tenure_type={year: "RENT_PRIVATELY" if home["rent"] else "OWNED_OUTRIGHT"})
    s = Simulation(situation=dict(people=pe, benunits=bu, households=hh), reform=reform)
    return {v: np.asarray(s.calculate(v, year)).astype(float) for v in P + B + HH}


res, meta = {}, {}
for year in years:
    homes = meta[year] = draw(year)
    for name, a in dict(none=("none",), entered=("entered",), earlier=("earlier",), one=("one",), reform=("entered", REFORM), reformnone=("none", REFORM)).items():
        for v, x in run(year, homes, *a).items(): res[f"{year}|{name}|{v}"] = x
    if tree == "head":
        for name, mode in (("none", "none"), ("entered", "entered")):
            for v, x in run(year, homes, mode, tfc=False).items(): res[f"{year}|{name}-uconly|{v}"] = x
            for v, x in run(year, homes, mode, uc=False).items(): res[f"{year}|{name}-tfconly|{v}"] = x
np.savez(out + ".npz", **res)
json.dump(meta, open(out + ".json", "w"))
