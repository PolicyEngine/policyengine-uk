import json, sys
import numpy as np
from policyengine_uk import Simulation
Q = "tax_free_childcare_eligible_declaration_periods"
DLA = dict(dla_sc_category="MIDDLE")
def run(year, homes):
    pe, bu, hh = {}, {}, {}
    for h, x in enumerate(homes):
        n = [f"p{h}_{i}" for i in range(len(x["people"]))]
        for a, p in zip(n, x["people"]): pe[a] = {k: {year: v} for k, v in p.items()}
        bu[f"b{h}"] = dict(members=n, is_married={year: len(x["people"]) > 2}, **{k: {year: v} for k, v in x.get("bu", {}).items()})
        hh[f"h{h}"] = dict(members=n, region={year: x["region"]}, rent={year: x["rent"]}, tenure_type={year: "RENT_PRIVATELY" if x["rent"] else "OWNED_OUTRIGHT"})
    s = Simulation(situation=dict(people=pe, benunits=bu, households=hh))
    r = {}
    for v in ("household_net_income", "universal_credit", "cost_of_living_support_payment", "tax_free_childcare", "childcare_grant", "forgoes_universal_credit_for_tax_free_childcare"):
        a = np.asarray(s.calculate(v, year)).astype(float)
        if v in ("tax_free_childcare", "childcare_grant"): a = np.bincount(np.repeat(np.arange(len(homes)), [len(x["people"]) for x in homes]), a)
        r[v] = a.tolist()
    return r
def adult(pay, **k): return dict(age=39, employment_income=pay, hours_worked=1900, is_parent=True, is_claimant_or_partner=True, **k)
def kid(born, year, x, **k): return dict(age=year - born, date_of_birth=born * 10000 + 505, childcare_expenses=x, is_parent=False, is_claimant_or_partner=False, **k)
out = {}
for y in range(2018, 2028):
    keys, homes = [], []
    for region in ("LONDON", "SCOTLAND"):
        for spend in (3650, 10000, 20000):
            for rent in (0, 12000):
                for pay in range(20000, 90001, 1000):
                    keys.append([region, spend, rent, pay, "lone"]); homes.append(dict(region=region, rent=rent, people=[adult(pay), kid(y - 13, y, spend, **DLA)]))
    for pay in range(8000, 40001, 500):
        for spend in (3650, 20000):
            keys.append(["LONDON", spend, 0, pay, "student"]); homes.append(dict(region="LONDON", rent=0, bu=dict(would_claim_uc_childcare=False), people=[adult(pay, childcare_grant_full_time_student=True, childcare_grant_student_finance_eligible=True), kid(y - 13, y, spend, **DLA)]))
            for q in (0, 1): keys.append(["LONDON", spend, 0, pay, f"student q{q}"]); homes.append(dict(region="LONDON", rent=0, bu={"would_claim_uc_childcare": False, Q: q}, people=[adult(pay, childcare_grant_full_time_student=True, childcare_grant_student_finance_eligible=True), kid(y - 13, y, spend, **DLA)]))
    a = [i for i, k in enumerate(keys) if " q" not in k[4]]; b = [i for i, k in enumerate(keys) if " q" in k[4]]
    out[y] = [dict(keys=[keys[i] for i in s], res=run(y, [homes[i] for i in s])) for s in (a, b)]
    # the same choice for a child who is entered as disabled: does the family's own choice leave it worse off than keeping the award?
    f = [dict(region="LONDON", rent=0, people=[adult(p), kid(y - 13, y, 10000, is_disabled_for_benefits=True)]) for p in range(20000, 90001, 1000)]
    u = [dict(x, bu=dict(would_claim_tfc=False)) for x in f]
    c, d = run(y, f)["household_net_income"], run(y, u)["household_net_income"]
    out[y].append([round(j - i, 2) for i, j in zip(c, d) if j - i > .01])
json.dump(out, open(sys.argv[1], "w"))
