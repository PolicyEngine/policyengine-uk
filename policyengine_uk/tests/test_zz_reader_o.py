import hashlib
import random
import numpy as np
import pytest
from policyengine_uk import Simulation

F = "is_before_first_september_following_16th_birthday"
L = "is_looked_after_by_local_authority"
REG = ["SCOTLAND", "WALES", "LONDON", "NORTHERN_IRELAND"]
SHOW = ["uc_childcare_element", "council_tax_reduction_working_age_childcare_deduction", "council_tax_reduction", "universal_credit", "household_net_income"]
MORE = ["tax_free_childcare", "scottish_child_payment", "housing_benefit", "pension_credit", "benefit_cap_reduction", "household_tax", "household_benefits", "marginal_tax_rate", "cliff_gap"]


def build(k, y, flagged):
    r = random.Random(55000 + k)
    P, B, H = {}, {}, {}
    for h in range(30):
        mem = []
        for b in range(2):
            a1 = r.choice([20, 28, 35, 41, 50, 58, 70])
            facts = []
            for a in [a1] + ([a1 + r.choice([-3, 0, 4])] if r.random() < 0.45 else []):
                f = {"age": max(a, 18), "employment_income": r.choice([0, 6000, 14000, 20000, 32000, 43000]), "weekly_hours": r.choice([0, 16, 35, 35])}
                if r.random() < 0.1:
                    f["childcare_expenses"] = r.choice([-300, 0, 500, 6000])
                if r.random() < 0.1:
                    f["self_employment_income"] = r.choice([-2000, 3000])
                facts.append(f)
            for _ in range(r.choice([0, 1, 2, 2, 3])):
                a = r.choice([0, 3, 9, 14, 15, 16, 16, 17, 17, 18])
                f = {"age": a, "childcare_expenses": r.choice([0, -50, 1200, 3000, 6000, 9999.99, 14567.72, 20000])}
                if r.random() < 0.12:
                    f[L] = True
                if a in (15, 16, 17):
                    md = r.choice([1007, 401, 406, 801, 831, 901, 902, 1006])
                    f["date_of_birth"] = (y - a - (1 if md > 1006 else 0)) * 10000 + md
                    x = r.random()
                    if x < 0.12:
                        f["pip_m"] = 1500
                    elif x < 0.2:
                        f["pip_dl"] = 3000
                    elif x < 0.26:
                        f["is_disabled_for_benefits"] = True
                    elif x < 0.38:
                        f["dla_m"] = 1500
                    elif x < 0.43:
                        f["dla_m_category"] = "LOWER"
                facts.append(f)
            names = [f"p{h}_{b}_{j}" for j in range(len(facts))]
            for n, f in zip(names, facts):
                P[n] = {q: {y: v} for q, v in f.items()}
            B[f"b{h}_{b}"] = {"members": names, "would_claim_uc": {y: r.random() < 0.7}, "uc_deduction_random_draw": {y: r.random() * 0.6}, "uc_latent_deduction_rate": {y: 0.15}, "uc_deduction_combination": {y: "ADVANCE_ONLY"}}
            mem += names
        H[f"h{h}"] = {"members": mem, "region": {y: REG[h % 4]}, "council_tax": {y: 1800}, "rent": {y: r.choice([0, 6000, 12000])}, "tenure_type": {y: "RENT_PRIVATELY"}}
    if flagged:
        one = [n for n, f in P.items() if f["age"][y] == 16]
        P[one[0]][F] = {y: True}
    return {"people": P, "benunits": B, "households": H}


VS = SHOW + ["tax_free_childcare", "scottish_child_payment", "housing_benefit", "pension_credit", "uc_deductions", "household_tax", "household_benefits", "marriage_allowance", "best_start_grant", "best_start_foods"]
CONF = [(2015, 0), (2016, 0), (2017, 0), (2019, 0), (2021, 0), (2022, 1), (2024, 0), (2025, 1), (2025, 0), (2026, 0), (2027, 1), (2030, 0)]


def run(k, y, flagged, ref):
    r = {"gov.dwp.universal_credit.means_test.reduction_rate": {"2015-01-01.2100-12-31": 0.45}} if ref else None
    s = Simulation(situation=build(k, y, flagged), reform=r)
    vals = {}
    n = s.populations["household"].count
    bu = np.asarray(s.populations["household"].members_entity_id)
    for v in VS:
        x = np.asarray(s.calculate(v, y), float)
        ent = s.tax_benefit_system.get_variable(v).entity.key
        o = bu if ent == "person" else np.arange(n)
        if ent == "benunit":
            o = np.zeros(len(x), int)
            o[np.asarray(s.populations["benunit"].members_entity_id)] = bu
        vals[v] = np.round(np.bincount(o, x, n), 2)
    return vals


def test_drawn():
    t = []
    for k, (y, ref) in enumerate(CONF):
        a, b = run(k, y, 0, ref), run(k, y, 1, ref)
        line = [f"{h}:" + "/".join(f"{a[v][h]:.0f}" for v in SHOW) + "#" + hashlib.md5("|".join(f"{a[v][h]:.1f}" for v in VS).encode()).hexdigest()[:3] for h in range(30)]
        for q in range(0, 30, 10):
            t.append(f"H{k} " + " ".join(line[q:q + 10]))
        d = [f"{h}:" + ",".join(f"{v[:12]}{b[v][h] - a[v][h]:+.0f}" for v in VS if abs(a[v][h] - b[v][h]) > 0.05) for h in range(30) if any(abs(a[v][h] - b[v][h]) > 0.05 for v in VS)]
        t.append(f"S{k} {y} ref{ref} " + " ".join(f"{v[:9]}={a[v].sum():.0f}" for v in VS))
        t.append(f"F{k} entry moves {len(d)}: " + " ".join(d))
    pytest.fail("TABLE\n" + "\n".join(t))
