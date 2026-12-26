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
    r = random.Random(77000 + k)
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
                facts.append(f)
            names = [f"p{h}_{b}_{j}" for j in range(len(facts))]
            for n, f in zip(names, facts):
                P[n] = {q: {y: v} for q, v in f.items()}
            B[f"b{h}_{b}"] = {"members": names, "would_claim_uc": {y: r.random() < 0.75}}
            mem += names
        H[f"h{h}"] = {"members": mem, "region": {y: REG[h % 4]}, "council_tax": {y: 1800}, "rent": {y: r.choice([0, 6000, 12000])}, "tenure_type": {y: "RENT_PRIVATELY"}}
    if flagged:
        one = [n for n, f in P.items() if f["age"][y] == 16]
        P[one[0]][F] = {y: True}
    return {"people": P, "benunits": B, "households": H}


def test_drawn():
    t = []
    for k, (y, flagged) in enumerate([(2015, 0), (2016, 1), (2018, 0), (2020, 1), (2022, 0), (2023, 1), (2024, 0), (2025, 1), (2025, 0), (2027, 1)]):
        s = Simulation(situation=build(k, y, flagged))
        c = s.clone()
        br = s.get_branch("copy")
        vals = {}
        for v in SHOW + MORE:
            for tag, q in (("", s), ("c", c), ("b", br)):
                if tag and v not in SHOW:
                    continue
                x = np.asarray(q.calculate(v, y), float)
                ent = s.tax_benefit_system.get_variable(v).entity.key
                if ent != "household":
                    x = np.asarray(s.populations["household"].sum(s.populations["benunit"].project(x) / s.populations["benunit"].project(s.populations["benunit"].nb_persons()) if ent == "benunit" else x), float)
                vals[tag + v] = np.round(x, 2) if v != "marginal_tax_rate" else np.round(x, 3)
        same = {tag: int(sum(np.abs(vals[tag + v] - vals[v]).max() > 0.011 for v in SHOW)) for tag in "cb"}
        t.append(f"SUM {y} flag{flagged} " + " ".join(f"{v[:9]}={vals[v].sum():.2f}" for v in SHOW + MORE) + f" copies differ {same}")
        line = []
        for h in range(30):
            row = "/".join(f"{vals[v][h]:.0f}" for v in SHOW) + f"/{vals['marginal_tax_rate'][h]:.2f}"
            line.append(f"{h}:{row}")
        for a in range(0, 30, 6):
            t.append(f"H{k} " + " ".join(line[a:a + 6]))
    pytest.fail("TABLE\n" + "\n".join(t))
