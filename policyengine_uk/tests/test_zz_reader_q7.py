import hashlib
import random
import pytest
from policyengine_uk import Simulation
from policyengine_uk.system import system

HAS = "ni_pip_supplementary_payment" in system.variables
NEW = ["pre_transfer_dla_weekly", "pip_at_reassessment_weekly", "ni_pip_supplementary_payment_weeks"]
CAP = {2015: 0, 2016: 38, 2017: 53, 2018: 53, 2019: 52, 2020: 0, 2021: 10, 2027: 52, 2028: 0, 2029: 0}
DLA = [21.8, 22.6, 55.1, 72.65, 77.45, 82.3, 92.29, 92.3, 92.31, 108.55, 139.75, 148.4, 184.3, 184.45]
PIP = [0, 28.7, 29.2, 72.65, 73.9, 82.3, 101.75, 108.55, 110.4, 137.25]
OUT = ["household_net_income", "hbai_household_net_income", "household_benefits", "gov_spending", "universal_credit",
       "housing_benefit", "pension_credit", "council_tax_benefit", "income_tax", "pip", "income_support", "northern_ireland_benefit_cap_payment"]


def cap(y):
    return CAP.get(y, 53)


def draw(year, n, new):
    r = random.Random(3607 * 100 + year)
    P, B, H, exp = {}, {}, {}, []
    yrs = [year - 3, year - 2, year - 1, year]
    for h in range(n):
        mem = []
        reg = r.choice(["NORTHERN_IRELAND"] * 3 + ["LONDON", "SCOTLAND", "WALES"])
        for f in range(r.choice([1, 1, 2])):
            names = []
            for a in range(r.choice([1, 2, 2, 3])):
                nm = f"p{h}_{f}_{a}"
                age = r.choice([17, 30, 52, 70]) if a < 2 else r.choice([4, 12, 17])
                q = {"age": {y: age for y in yrs}, "employment_income": {y: r.choice([0, 0, 9000, 31000]) for y in yrs},
                     "private_pension_income": {year: r.choice([0, 0, 5200])}, "pip": {year: r.choice([0, 1500, 4279.6])}}
                dla = pip = None
                wk = {}
                if r.random() < .55 and age >= 16:
                    t = r.choice(yrs)
                    dla, pip = r.choice(DLA), r.choice(PIP)
                    q[NEW[0]] = {t: dla}
                    q[NEW[1]] = {t: pip}
                    if t < year and r.random() < .3:
                        q[NEW[0]][t + 1] = dla = r.choice(DLA)
                    if t < year and r.random() < .3:
                        q[NEW[1]][t + 1] = pip = r.choice(PIP)
                    wk = {t: r.choice([0, 1, 10, 26, 40, 52, 53, 54, -2])}
                    if t < year:
                        wk[t + 1] = r.choice([0, 13, 26, 30, 52])
                    if t < year - 1 and r.random() < .3:
                        wk[t + 2] = 5
                    q[NEW[2]] = dict(wk)
                if not new:
                    for k in NEW:
                        q.pop(k, None)
                P[nm] = q
                names.append(nm)
                c = lambda y: min(max(wk.get(y, 0), 0), cap(y)) if y >= 2015 else 0
                w = min(c(year), 53 - c(year - 1))
                if c(year - 2) or c(year - 3):
                    w = 0
                loss = round((dla or 0) * 100) - round((pip or 0) * 100)
                e = (loss * 3 // 4) * w / 100 if dla and pip and loss >= 1000 and reg == "NORTHERN_IRELAND" and year >= 2016 else 0
                exp.append(e)
            B[f"f{h}_{f}"] = {"members": names, "would_claim_uc": {year: r.random() < .7}}
            mem += names
        H[f"h{h}"] = {"members": mem, "region": {y: reg for y in yrs}, "rent": {year: r.choice([0, 6000])}, "tenure_type": {year: "RENT_PRIVATELY"}}
    return {"people": P, "benunits": B, "households": H}, exp



def test_base():
    for year in range(2018, 2030):
        base, _ = draw(year, 60, False)
        s = Simulation(situation=base)
        print(year, " ".join(f"{hashlib.sha256(s.calculate(v, year).tobytes()).hexdigest()[:10]}/{s.calculate(v, year).sum():.0f}" for v in OUT))
    pytest.fail("table")
