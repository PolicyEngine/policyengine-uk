"""Throwaway."""
import os, pickle, subprocess, sys, tempfile
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[2]
CHILD = r'''
import random, sys, pickle
import numpy as np
import policyengine_uk
root, out = sys.argv[1:]
assert policyengine_uk.__file__.startswith(root), policyengine_uk.__file__
from policyengine_uk import Simulation
from policyengine_uk.system import system
CAS, SCS, PRE, LEG, NOE, NOW = "carers_allowance_supplement", "scottish_carer_supplement", "income_tax_before_winter_fuel_payment_charge", "legacy_means_test_income_tax", "pension_credit_income_tax_without_earnings", "pension_credit_income_tax_without_employment_income"
HAS = CAS in system.variables
AW = ["income_support", "jsa_income", "esa_income", "pension_credit", "housing_benefit", "council_tax_benefit", "universal_credit", "tax_credits"]
ZERO = {SCS: 0, **({CAS: 0} if HAS else {})}
def sim(year, homes):
    at = lambda d: {k: {year: v} for k, v in d.items() if k in system.variables}
    P, B, H = {}, {}, {}
    for i, (people, b, h) in enumerate(homes):
        n = [f"p{i}_{j}" for j in range(len(people))]
        P.update({x: at(p) for x, p in zip(n, people)}); B[f"b{i}"] = {"members": n, **at(b)}; H[f"h{i}"] = {"members": n, **at({"country": "SCOTLAND", **h})}
    return Simulation(situation={"people": P, "benunits": B, "households": H})
def get(s, year, names, to="household"):
    return {v: np.asarray(s.calculate(v, year, map_to=to), dtype=float) for v in names if v in system.variables}
def add(homes, extra):
    k = 0; res = []
    for people, b, h in homes:
        new = []
        for p in people: new.append({**p, **extra(k, p)}); k += 1
        res.append((new, b, h))
    return res
def adult(r, old, carer):
    p = {"age": r.choice([67, 72, 80]) if old else r.choice([24, 40, 58]), "care_hours": 40 if carer else 0}
    if r.random() < .5: p["employment_income"] = r.choice([900, 5000, 6500, 9000, 12570, 25000])
    if r.random() < .1: p["self_employment_income"] = r.choice([-2000, 500, 3000])
    if r.random() < .75: p["private_pension_income"] = r.choice([3000, 7700, 8200, 8700, 9500, 12000, 15000])
    p["state_pension"] = r.choice([0, 0, 1000, 3000, 9000]) if old else 0
    if r.random() < .3: p["savings_interest_income"] = r.choice([400, 5000, 6000])
    if r.random() < .15: p["dividend_income"] = r.choice([400, 5000])
    if r.random() < .15: p["property_income"] = r.choice([900, 12000])
    return p
def draw(year, n):
    r = random.Random(36050 + year); res = []
    for i in range(n):
        old = r.random() < .5; people = [adult(r, old, True)]
        if r.random() < .6: people.append(adult(r, old if r.random() < .8 else not old, r.random() < .3))
        if r.random() < .5:
            for p in people: p.pop("employment_income", 0); p.pop("self_employment_income", 0)
        x = r.choice([None, "income_support_reported", "esa_income_reported", "jsa_income_reported", "working_tax_credit_reported"])
        if x and people[0]["age"] < 66: people[0][x] = 1
        res.append((people, {"would_claim_uc": r.random() < .15}, {"tenure_type": "RENT_FROM_COUNCIL", "rent": r.choice([5000, 9000, 14000]), "council_tax": r.choice([1500, 2500])}))
    return res

root_out = []
PV = [PRE, LEG, NOE, NOW]
DET = [PRE, "legacy_means_test_deducted_income_tax", "legacy_means_test_uncounted_income_tax_without_earnings", "legacy_means_test_uncounted_benefit_income_tax", LEG, NOE, "makes_marriage_allowance_election", CAS, "carers_allowance", "employment_income"]
R = {}
import pickle as pk
for y, picks in ((2018, (9, 33, 100)), (2021, (19, 51, 70))):
    homes = draw(y, 110)
    if HAS:
        pa = get(sim(y, homes), y, PV, "person"); pz = get(sim(y, add(homes, lambda k, p: ZERO)), y, PV, "person"); pk.dump((pa, pz), open(out + f".{y}", "wb"))
    else:
        import time, os
        f = out.replace("main", "repair") + f".{y}.done"
        while not os.path.exists(f): time.sleep(1)
        pa, pz = pk.load(open(f[:-5], "rb"))
    if HAS: open(out + f".{y}.done", "w").close()
    r = random.Random(7 * y); n = len(pa[PRE]); s = pa[PRE] - pz[PRE]
    T = [round(float(r.choice([-300, -760, pa[PRE][k] + 150, max(0, pa[PRE][k] - 200), pa[PRE][k], 2500])), 2) for k in range(n)]
    f = [r.choice([0, .4, 1]) for _ in range(n)]; L = [round(float(pa[LEG][k] * f[k]), 2) for k in range(n)]
    start = 0; at = {}
    for i, h in enumerate(homes): at[i] = start; start += len(h[0])
    for i in picks:
        people, b, h = homes[i]; k0 = at[i]; m = len(people)
        for tag, ent, zer in (("calc", [{}] * m, [ZERO] * m), ("both", [{PRE: T[k0 + j], LEG: min(max(T[k0 + j], 0), L[k0 + j])} for j in range(m)], [{PRE: T[k0 + j] - float(s[k0 + j]), LEG: min(max(T[k0 + j], 0), L[k0 + j]), **ZERO} for j in range(m)])):
            for lab, e in (("asis", ent), ("zero", zer)):
                q = sim(y, [([{**p, **e[j]} for j, p in enumerate(people)], b, h)])
                d = get(q, y, DET, "person"); w = get(q, y, AW + ["housing_benefit_applicable_income", "pension_credit_income", "housing_benefit_net_earnings"])
                R[y, i, tag, lab] = (str([{**p, **e[j]} for j, p in enumerate(people)]) + str(b) + str(h), {v: np.round(x, 2).tolist() for v, x in d.items()}, {v: round(float(x[0]), 2) for v, x in w.items() if x[0]})
pickle.dump(R, open(out, "wb"))
'''
def test_detail():
    top = Path(tempfile.mkdtemp()); (top / "child.py").write_text(CHILD); where = {"repair": ROOT, "main": top / "main"}
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", "6c0385914294ec17b1383a657db6980a1acd464f"], check=True, cwd=ROOT)
    subprocess.run(["git", "worktree", "add", "-q", "--detach", str(top / "main"), "6c0385914294ec17b1383a657db6980a1acd464f"], check=True, cwd=ROOT)
    ps = {}
    for n, path in where.items():
        ps[n] = subprocess.Popen([sys.executable, str(top / "child.py"), str(path), str(top / f"{n}.pkl")], cwd=top, env={**os.environ, "PYTHONPATH": str(path), "OMP_NUM_THREADS": "1"}, stdout=open(top / f"{n}.txt", "w"), stderr=subprocess.STDOUT)
    bad = [n + (top / f"{n}.txt").read_text()[-1500:] for n in ("repair",) if ps[n].wait()]
    if bad: ps["main"].kill(); pytest.fail(bad[0])
    if ps["main"].wait(): pytest.fail((top / "main.txt").read_text()[-1500:])
    D = {n: pickle.load(open(top / f"{n}.pkl", "rb")) for n in where}; out = []
    keep = {(2018, 100): "both", (2021, 70): "both"}
    ab = lambda t: t.replace("legacy_means_test_", "").replace("income_tax_before_winter_fuel_payment_charge", "PRE").replace("income_tax", "tax").replace("pension_credit_", "PC_").replace("housing_benefit", "HB").replace("without_earnings", "NE").replace("income", "inc").replace("'", "")
    for k, (inp, d, w) in D["repair"].items():
        if keep.get(k[:2], "calc") != k[2]: continue
        if k[3] == "asis": out.append(f"## {k[:3]} {inp}")
        out.append(f"new {k[3]} {d} {w}")
        out.append(f"main {k[3]} {D['main'][k][1]} {D['main'][k][2]}")
    text = [ab(x) for x in out]
    pytest.fail("\n" + "\n".join(x[i:i + 385] for x in text for i in range(0, len(x), 385)))
