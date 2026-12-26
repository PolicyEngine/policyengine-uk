"""Throwaway: the mortgage interest loan against separate sums from the Regulations."""
import random
from datetime import date
from fractions import Fraction as F
import numpy as np
import pytest
from policyengine_uk import Simulation
S = "support_for_mortgage_interest_"
# SI 2002/1792 Sch II para 14 at 15 April of each year (IS, JSA and ESA are the same): full, lowest, then (edge, amount)
W = {2018: (98.30, 15.25, [(139, 35), (204, 48.05), (265, 78.65), (354, 89.55), (439, 98.30)]),
     2019: (100.65, 15.60, [(143, 35.85), (209, 49.20), (272, 80.55), (363, 91.70), (451, 100.65)]),
     2021: (102.85, 15.95, [(149, 36.65), (217, 50.30), (283, 82.30), (377, 93.70), (469, 102.85)]),
     2023: (116.75, 18.10, [(162, 41.60), (236, 57.10), (308, 93.40), (410, 106.35), (511, 116.75)]),
     2024: (124.55, 19.30, [(176, 44.40), (256, 60.95), (334, 99.65), (445, 113.50), (554, 124.55)]),
     2025: (126.65, 19.65, [(183, 45.15), (266, 62.00), (348, 101.35), (463, 115.45), (577, 126.65)]),
     2026: (131.45, 20.40, [(192, 46.85), (279, 64.35), (365, 105.20), (485, 119.85), (605, 131.45)])}
RATES = [(date(2018, 4, 6), "0.0261"), (date(2021, 4, 12), "0.0209"), (date(2023, 5, 10), "0.0265"), (date(2023, 12, 11), "0.0316"), (date(2024, 9, 9), "0.0366")]
REG = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
KINDS = ["worker", "couple", "idle", "student", "pc", "is25", "is30", "jsa25", "esa_assess", "esa_support", "esa_assess30", "uc22", "uc22work", "uc30", "ops", "lodger", "lodger_kin", "teen", "daughter_in_unit"]

def band(inc, year):
    full, low, bands = W[year]; a = low
    for e, m in bands:
        if inc >= e: a = m
    return a

def loan(year, ben, debt, limit, ded, months, region):
    a, b = date(year, 4, 6), date(year + 1, 4, 6); n = (b - a).days
    wait = {"UC": 9 if year < 2023 else 3, "PC": 0}.get(ben, 9); first = F(max(0, wait - months), 12)
    last = F(1)
    if ben == "ESA" and year == 2026: last = F(((date(2026, 10, 1) if region == "NORTHERN_IRELAND" else date(2026, 7, 1)) - a).days, n)
    t = F(0)
    for i, (d, r) in enumerate(RATES):
        e = RATES[i + 1][0] if i + 1 < len(RATES) else b
        lo, hi = F((min(max(d, a), b) - a).days, n), F((min(max(e, a), b) - a).days, n)
        t += max(F(0), min(hi, last) - max(lo, first)) * max(F(0), min(debt, limit) * F(r) - ded)
    return float(t)

def make(rng, year, n):
    P, B, H, exp = {}, {}, {}, []
    y = lambda d: {k: {year: v} for k, v in d.items()}
    full, low, bands = W[year]
    for h in range(n):
        ben = rng.choice(["IS", "JSA", "ESA", "PC", "UC"]); region = rng.choice(REG)
        debts = [rng.choice([1000, 40000, 100000, 130000, 200000, 250000])]
        if rng.random() < .3: debts.append(rng.choice([20000, 60000, 100000]))
        blind = rng.random() < .1; members = []; charges = []; label = []
        owners = []
        for f, debt in enumerate(debts):
            b_ = ben if f == 0 else rng.choice(["IS", "JSA", "ESA", "PC"])
            nm = [f"o{h}_{f}"] + ([f"q{h}_{f}"] if rng.random() < .3 else [])
            for m in nm: P[m] = y({"age": 75 if b_ == "PC" else 50, "is_blind": blind and f == 0, "is_claimant_or_partner": True})
            u = {"would_claim_uc": b_ == "UC", "would_claim_pc": b_ == "PC", "would_claim_housing_benefit": False, "would_claim_child_benefit": False, S + "loan_capital": debt}
            if b_ == "IS": u["income_support"] = 4000
            if b_ == "JSA": u["claimant_or_partner_jsa_income"] = 4000
            if b_ == "ESA": u["claimant_or_partner_esa_income"] = 4000
            mo = rng.choice([12, 12, 0, 5]); u[S + "months_on_benefit"] = mo
            owners.append((f"B{h}_{f}", b_, debt, mo, nm, u)); members += nm
        for k in range(rng.choice([0, 1, 1, 2, 3])):
            kind = rng.choice(KINDS); label.append(kind); nm = [f"n{h}_{k}"]; x = {"age": 30}; u = {"would_claim_uc": False, "would_claim_pc": False, "would_claim_housing_benefit": False, "would_claim_child_benefit": False}; c = low
            edge = rng.choice([e for e, _ in bands]); inc = edge * 52 + rng.choice([0, 0, -52, 52]); wage = {"employment_income": inc, "weekly_hours": rng.choice([16, 40])}
            if kind in ("worker", "ops", "daughter_in_unit"): x |= wage; c = band(inc / 52, year)
            if kind == "ops": x["is_away_on_armed_forces_operations"] = True
            if kind == "couple":
                nm.append(f"m{h}_{k}"); x |= wage; c = band((inc + 5200) / 52, year)
            if kind == "student": x = {"age": 21, "current_education": "TERTIARY", "weekly_hours": 0}; c = 0
            if kind == "pc": x = {"age": 80}; u["would_claim_pc"] = True; c = 0
            if kind == "is25": x = {"age": 24}; u["income_support"] = 3000; x["income_support_reported"] = 3000; c = 0
            if kind == "is30": x["income_support_reported"] = 3000; u["income_support"] = 3000
            if kind == "jsa25": x = {"age": 24, "jsa_income_reported": 3000}; u["claimant_or_partner_jsa_income"] = 3000; u["jsa_income"] = 3000; c = 0
            if kind.startswith("esa"):
                x = {"age": 30 if kind.endswith("30") else 24, "esa_income_reported": 3700, "esa_includes_support_component": kind == "esa_support"}
                u["claimant_or_partner_esa_income"] = 3700; u["esa_income"] = 3700; c = 0 if kind == "esa_assess" else low
            if kind.startswith("uc"):
                u["would_claim_uc"] = True; x = {"age": 30 if kind == "uc30" else 22}
                if kind == "uc22work": x |= {"employment_income": 1000, "weekly_hours": 5}
                c = 0 if kind == "uc22" else low
            if kind == "lodger": x |= wage | {"rent_paid_as_lodger": 4000}; c = 0
            if kind == "lodger_kin": x |= wage | {"rent_paid_as_lodger": 4000, "householder_relationship": "CLOSE_RELATIVE"}; c = band(inc / 52, year)
            if kind == "teen": x = {"age": 17, "employment_income": 9000, "weekly_hours": 40}; c = 0
            for i, m in enumerate(nm):
                P[m] = y(dict(x)) if i == 0 else y({"age": 28, "employment_income": 5200, "weekly_hours": 5})
            if kind == "daughter_in_unit": P[nm[0]]["is_claimant_or_partner"] = {year: False}; owners[0][4].append(nm[0])
            else: B[f"N{h}_{k}"] = {"members": nm, **y(u)}
            members += nm; charges.append(c)
        tot = sum(debts)
        for i, (b, b_, debt, mo, nm, u) in enumerate(owners):
            B[b] = {"members": nm, **y(u)}
            share = [np.floor(c * 100 * debt / tot + .5 + 1e-9) / 100 for c in charges]
            ded = 0 if b_ == "UC" or (blind and i == 0) else 52 * sum(share)
            exp.append((b, loan(year, b_, debt, 100000 if b_ == "PC" else 200000, F(round(ded * 100), 100), mo, region), b_, debt, label, region, blind and i == 0, len(debts), charges))
        hh = {"region": region, "tenure_type": "OWNED_WITH_MORTGAGE"}
        H[f"h{h}"] = {"members": members, **y(hh)}
    return dict(people=P, benunits=B, households=H), exp


def test_diag():
    rows = []
    for year in (2018, 2021, 2026):
        for kind in ("pc", "uc22", "couple", "is25", "jsa25"):
            global KINDS
            old = KINDS; KINDS = [kind]; rng = random.Random(5); n = 0
            while n < 2:
                s, exp = make(rng, year, 1)
                if len(exp) > 1 or len(exp[0][4]) != 1 or exp[0][2] == "UC" or exp[0][6]: continue
                n += 1; sim = Simulation(situation=s); c = lambda v: np.round(np.asarray(sim.calculate(v, year), float), 2).tolist()
                inc = [p.get("employment_income", {}).get(year) for p in s["people"].values()]
                rows.append(f"ZZ {year} {kind} {exp[0][2]} {exp[0][5]} exp {exp[0][8]} got {c(S+'non_dependant_deductions')[0]/52:.2f} loan {c(S+'loan')} / {exp[0][1]:.2f} pc {c('pension_credit')} {c('is_on_pension_credit')} uc {c('universal_credit_pre_benefit_cap')} {c('is_uc_assessed_claimant')} is {c('is_on_income_support')} jsa {c('is_on_income_based_jsa')} inc {inc} wtc {c('working_tax_credit')} gross {c('housing_benefit_non_dep_gross_income')}"[:395])
            KINDS = old
    pytest.fail("\n" + "\n".join(rows))
