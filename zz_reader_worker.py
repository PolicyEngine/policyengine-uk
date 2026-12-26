"""usage: worker.py ROOT YEAR OUT MODE"""
import sys, random, json
root, year, out, mode = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
sys.path.insert(0, root)
import numpy as np
import policyengine_uk
assert policyengine_uk.__file__.startswith(root + "/"), policyengine_uk.__file__
from policyengine_uk import Simulation
from policyengine_uk.system import system
NEW = "carers_allowance_supplement"
HAS = NEW in system.variables
LIMIT = {2015: 110, 2016: 110, 2017: 116, 2018: 120, 2019: 123, 2020: 128, 2021: 128, 2022: 132, 2023: 139, 2024: 151, 2025: 196}
REG = {"SCOTLAND": "SCOTLAND", "WALES": "WALES", "NORTHERN_IRELAND": "NORTHERN_IRELAND", "ENGLAND": "NORTH_WEST"}

def homes(n, seed):
    r = random.Random(seed); hs = []
    lim = LIMIT.get(year, 204) * 52
    for i in range(n):
        country = r.choices(list(REG), [6, 1, 1, 2])[0]
        def adult(old, carer):
            a = {"age": r.choice([66, 67, 68, 70, 76, 80, 88]) if old else r.choice([18, 24, 31, 40, 52, 61])}
            a["care_hours"] = r.choice([35, 40, 60]) if carer else r.choice([0, 0, 0, 20, 34, 35])
            a["employment_income"] = r.choices([0, 900, 3000, 6500, lim, lim + 1, 12570, 20000, 43000, 100500, 130000], [8, 1, 1, 2, 2, 1, 1, 1, 1, .4, .3])[0]
            a["self_employment_income"] = r.choices([0, -5000, 500, 4000, 15000], [10, 1, 1, 1, 1])[0]
            a["private_pension_income"] = r.choices([0, 3000, 7651, 8200, 12000, 15000, 26000, 60000], [5, 2, 2, 2, 2, 2, 1, 1] if old else [12, 1, 1, 1, 1, 1, .5, .3])[0]
            a["state_pension"] = r.choice([0, 0, 1000, 3000, 6000, 9500]) if old else 0
            a["savings_interest_income"] = r.choices([0, 300, 4000, 6000], [10, 2, 1, 1])[0]
            a["property_income"] = r.choices([0, 700, 6000, 12000], [12, 1, 1, 1])[0]
            a["dividend_income"] = r.choices([0, 400, 5000], [12, 1, 1])[0]
            a["miscellaneous_income"] = r.choices([0, 1500], [14, 1])[0]
            a["weekly_hours"] = 0 if a["employment_income"] + a["self_employment_income"] <= 0 else r.choice([10, 16, 30, 37])
            a["employee_pension_contributions"] = r.choices([0, 600], [8, 1])[0] if a["employment_income"] > 3000 else 0
            a["gift_aid"] = r.choices([0, 200], [14, 1])[0]
            a["esa_contrib_reported"] = 0 if old else r.choices([0, 3000], [12, 1])[0]
            a["esa_income_reported"] = 0 if old else r.choices([0, 2000], [10, 1])[0]
            a["jsa_income_reported"] = 0 if old else r.choices([0, 1500], [14, 1])[0]
            a["blind_persons_allowance"] = 0
            del a["blind_persons_allowance"]
            return a
        fams = []
        for k in range(r.choices([1, 2], [3, 1])[0]):
            old = r.random() < .45; people = [adult(old, r.random() < .65)]
            if r.random() < .5: people.append(adult(old if r.random() < .8 else not old, r.random() < .4))
            for a in people: a["is_claimant_or_partner"] = True
            for c in range(r.choices([0, 1, 2], [6, 2, 1])[0]):
                people.append({"age": r.choice([1, 6, 12]), "care_hours": 0, "is_claimant_or_partner": False})
            b = {"would_claim_uc": r.random() < .35, "claims_all_entitled_benefits": True}
            wtc = r.random() < .3
            people[0]["working_tax_credit_reported"] = 1 if wtc else 0
            people[0]["child_tax_credit_reported"] = 1 if wtc else 0
            fams.append((people, b))
        h = {"country": country, "region": REG[country], "tenure_type": r.choice(["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"]), "council_tax": r.choice([900, 1500, 2600]), "savings": r.choices([0, 5000, 9000, 14000], [6, 1, 1, 1])[0]}
        h["rent"] = 0 if h["tenure_type"] == "OWNED_OUTRIGHT" else r.choice([5000, 9000, 14000])
        hs.append((fams, h))
    return hs

def situation(hs, extra=None):
    at = lambda d: {k: {year: v} for k, v in d.items()}
    P, B, H = {}, {}, {}
    for i, (fams, h) in enumerate(hs):
        names = []
        for k, (people, b) in enumerate(fams):
            mem = []
            for j, a in enumerate(people):
                n = f"p{i}_{k}_{j}"; P[n] = at({**a, **(extra or {})}); mem.append(n)
            B[f"b{i}_{k}"] = {"members": mem, **at(b)}; names += mem
        H[f"h{i}"] = {"members": names, **at(h)}
    return {"people": P, "benunits": B, "households": H}

OUT = """carers_allowance carer_support_payment scottish_carer_supplement social_security_income income_tax national_insurance income_support jsa_income esa_income pension_credit housing_benefit working_tax_credit child_tax_credit tax_credits universal_credit council_tax_benefit household_benefits hbai_benefits household_net_income hbai_household_net_income gov_spending household_tax marriage_allowance uc_earned_income uc_unearned_income income_support_applicable_income housing_benefit_applicable_income pension_credit_income council_tax_reduction_applicable_income council_tax_reduction_net_earnings housing_benefit_net_earnings income_support_net_earnings tax_credits_current_year_income housing_benefit_non_dep_deductions child_benefit CB_HITC winter_fuel_allowance pre_budget_change_household_net_income""".split()
WF = "winter_fuel_allowance"
def run(sit, names, reform=None):
    sim = Simulation(situation=sit, reform=reform); d = {}
    for v in names:
        if v not in system.variables: continue
        d[v] = np.asarray(sim.calculate(v, year, map_to="household"), dtype=float)
    return d

zero = {"scottish_carer_supplement": 0, **({NEW: 0} if HAS else {})}
if mode == "draw":
    hs = homes(240, 77_000 + year); res = {}
    names = OUT + [NEW]
    for tag, extra, reform in (("asis", None, None), ("zero", zero, None),
        ("ref", None, {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {f"{year}-01-01.2100-12-31": 9000}, "gov.hmrc.income_tax.rates.scotland.pre_starter_rate" if False else "gov.social_security_scotland.carer_support_payment.supplement": {f"{year}-01-01.2100-12-31": 0}})):
        for v, x in run(situation(hs, extra), names, reform).items(): res[f"{tag}|{v}"] = x
    np.savez(out, **res)
elif mode == "all":
    hs = homes(70, 991_000 + year); sim = Simulation(situation=situation(hs)); res = {}; bad = []
    for v, x in system.variables.items():
        if x.value_type not in (float, int, bool) or str(x.definition_period) not in ("year", "YEAR", "DateUnit.YEAR"): continue
        try: res[v] = np.asarray(sim.calculate(v, year, map_to="household"), dtype=float)
        except Exception as e: bad.append(v)
    res["__bad"] = np.array(bad); np.savez(out, **res)
