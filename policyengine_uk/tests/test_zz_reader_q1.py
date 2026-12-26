"""Throwaway: what a claim brings beside the award, and a student who claims. Not for merging."""
import numpy as np
import pytest
from policyengine_uk import Simulation

def sim(y, pay, region, spend, adult, bu, dla=True):
    k = dict(age=13, date_of_birth=(y - 13) * 10000 + 505, childcare_expenses=spend, is_parent=False, is_claimant_or_partner=False)
    if dla: k["dla_sc_category"] = "MIDDLE"
    a = dict(age=39, employment_income=pay, hours_worked=1900, is_parent=True, is_claimant_or_partner=True, **adult)
    t = lambda d: {n: {y: v} for n, v in d.items()}
    return Simulation(situation=dict(people=dict(a=t(a), k=t(k)), benunits=dict(b=dict(members=["a", "k"], **t(bu))), households=dict(h=dict(members=["a", "k"], region={y: region}))))

def test_last():
    L = []
    for y, pay in ((2026, 60000), (2027, 62000), (2023, 50000)):
        x, z = sim(y, pay, "SCOTLAND", 10000, {}, dict(would_claim_uc=True)), sim(y, pay, "SCOTLAND", 10000, {}, dict(would_claim_tfc=False))
        d = []
        for q_ in (x, z): q_.calculate("household_net_income", y)
        for v in x.tax_benefit_system.variables:
            try:
                p, q = (s.get_holder(v).get_array(y) for s in (x, z))
                p, q = float(np.asarray(p).sum()), float(np.asarray(q).sum())
            except Exception: continue
            if 20 < abs(p - q) < 2600 and "income" not in v and "poverty" not in v: d.append(f"{v} {q:.0f}->{p:.0f}")
        L.append(f"{y} Scotland {pay}: UC claim -> branch's choice: " + "; ".join(d) + f"; net {z.calculate('household_net_income', y)[0]:.2f}->{x.calculate('household_net_income', y)[0]:.2f}")
    ST = dict(childcare_grant_full_time_student=True, childcare_grant_student_finance_eligible=True)
    for name, bu in (("no UC", dict(would_claim_uc=False)), ("no UC, no UC childcare", dict(would_claim_uc=False, would_claim_uc_childcare=False)), ("no UC, no UC childcare, no TFC", dict(would_claim_uc=False, would_claim_uc_childcare=False, would_claim_tfc=False))):
        s = sim(2026, 14000, "LONDON", 3650, ST, bu)
        L.append(f"student 14000 {name}: grant {s.calculate('childcare_grant', 2026).sum():.2f} tfc {s.calculate('tax_free_childcare', 2026).sum():.2f} net {s.calculate('household_net_income', 2026)[0]:.2f}")
    pytest.fail("\n".join(x[i:i+390] for x in L for i in range(0, len(x), 390)), pytrace=False)
