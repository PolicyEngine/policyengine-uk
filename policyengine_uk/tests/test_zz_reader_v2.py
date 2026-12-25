"""Throwaway: drawn made-up households, no new inputs. Compare the digests of two commits."""
import hashlib, random
import numpy as np, pytest
from policyengine_uk import Simulation

NATIONS = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
OUT = ["household_net_income", "hbai_household_net_income", "household_benefits", "gov_spending", "income_tax",
       "state_pension", "pension_credit", "guarantee_credit", "savings_credit", "minimum_guarantee", "housing_benefit",
       "council_tax_benefit", "universal_credit", "carers_allowance", "carer_support_payment", "winter_fuel_allowance"]
RATE = {2015: (115.95, 155.65, 151.20), 2018: (125.95, 164.35, 163.0), 2021: (137.6, 179.6, 177.1), 2024: (169.5, 221.2, 218.15),
        2025: (176.45, 230.25, 227.10), 2026: (184.9, 241.3, 238.0), 2029: (184.9, 241.3, 238.0), 2033: (184.9, 241.3, 238.0)}

def homes(year, n=160):
    r = random.Random(f"v2-{year}")
    b, new, g = RATE[year]
    s = {"people": {}, "benunits": {}, "households": {}}
    for h in range(n):
        members = []
        for f in range(r.choice([1, 1, 2])):
            fam = []
            for a in range(r.choice([1, 1, 2])):
                p = f"p{h}_{f}_{a}"
                old = r.random() < .55
                age = r.choice([66, 67, 68, 70, 75, 80, 85, 90]) if old else r.choice([18, 19, 24, 25, 35, 45, 60, 64])
                q = {"age": age, "care_hours": r.choice([0, 0, 0, 34, 35, 50]), "savings_interest_income": r.choice([0, 0, 300]),
                     "private_pension_income": r.choice([0, 0, 1040, 5200, 13000]) if age > 55 else 0,
                     "employment_income": r.choice([0, 0, 5000, 10608, 12570, 30000, 60000]) if age < 70 else 0,
                     "self_employment_income": r.choice([0, 0, 0, -2000, 8000]) if age < 70 else 0,
                     "attendance_allowance_reported": r.choice([0, 0, 0, 3000]) if old else 0,
                     "weekly_hours": r.choice([0, 15, 16, 35])}
                if old:
                    q["state_pension_reported"] = 52 * r.choice([0, 60, b, new, new + 25, g, g - .01, g + .01, 120])
                s["people"][p] = {k: {year: v} for k, v in q.items()}
                fam.append(p)
            for c in range(r.choice([0, 0, 0, 1, 2]) if age < 60 else 0):
                p = f"c{h}_{f}_{c}"; s["people"][p] = {"age": {year: r.choice([1, 8, 15])}}; fam.append(p)
            s["benunits"][f"b{h}_{f}"] = {"members": fam, "claims_all_entitled_benefits": {year: True}}
            members += fam
        ten = r.choice(["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT", "OWNED_OUTRIGHT"])
        s["households"][f"h{h}"] = {"members": members, "country": {year: NATIONS[h % 4]}, "tenure_type": {year: ten},
            "rent": {year: r.choice([5200, 9000]) if "RENT" in ten else 0}, "council_tax": {year: 1500},
            "housing_service_charges": {year: r.choice([0, 1040])}, "savings": {year: r.choice([0, 0, 12000, 20000])}}
    return s

def test_table():
    rows = []
    for reform in (None, {"gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.SINGLE": {"2015-01-01.2035-12-31": 260.0}}):
        for y in RATE:
            sim = Simulation(situation=homes(y), reform=reform)
            nat = [NATIONS[i % 4] for i in range(160)]
            cells = []
            for v in OUT:
                x = np.round(np.asarray(sim.calculate(v, y), dtype=float), 2) + 0.0
                cells.append(hashlib.sha1(x.tobytes()).hexdigest()[:6])
            hn = np.asarray(sim.calculate("household_net_income", y), dtype=float)
            rows.append(f"{y} {'R' if reform else '-'} " + " ".join(cells) + " " + " ".join(f"{hn[[i for i in range(160) if nat[i]==c]].sum():.2f}" for c in NATIONS))
    pytest.fail("\n".join(["TABLE"] + rows))
