"""Throwaway comparison of main, the bundle and the repair on made-up homes."""
import os, pickle, subprocess, sys, tempfile
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
COMMITS = {"main": "6c0385914294ec17b1383a657db6980a1acd464f", "bundle": "00ae7a88ef86a099b5488f34fc2e1776a07a1969"}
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
R = {}
# 1. the named homes
NO = {"would_claim_uc": False}; T = {"tenure_type": "RENT_FROM_COUNCIL", "rent": 9000, "council_tax": 1500}
A = {"age": 70, "care_hours": 40, "state_pension": 0, "employment_income": 6000, "property_income": 12000, "savings_interest_income": 6000}
B_ = {"age": 70, "care_hours": 40, "state_pension": 0, "employment_income": 12570, "self_employment_income": 500, "private_pension_income": 8200, "savings_interest_income": 6000}
NAMES = ["income_tax", PRE, "legacy_means_test_deducted_income_tax", "pension_credit", "housing_benefit", "council_tax_benefit", "household_net_income", CAS, SCS]
R["named"] = {t: get(sim(2026, [([p], NO, T)]), 2026, NAMES) for t, p in {"A": A, "A supplement 0": {**A, SCS: 0}, "B": B_, "B supplement 0": {**B_, SCS: 0}, "B no care": {**B_, "care_hours": 0}, "B no care benefits": {**B_, SCS: 0, "carer_support_payment": 0, "carers_allowance": 0}}.items()}
# 2. entered awards of w weeks, alone or with a year of overlapping State Pension
RATE = {2018: 64.6, 2019: 66.15, 2020: 67.25, 2021: 67.6, 2022: 69.7, 2023: 76.75, 2024: 81.9, 2025: 83.3}
for y, r in RATE.items():
    b = "carers_allowance" if y < 2024 else "carer_support_payment"; o = "carer_support_payment" if y < 2024 else "carers_allowance"
    for ch in (0, 40):
        R["weeks", y, ch] = get(sim(y, [([{"age": 35, "care_hours": ch, b: round(w * r, 2), o: 0}], {}, {}) for w in range(0, 53)] + [([{"age": 70, "care_hours": ch, "state_pension": 52 * 50.0, b: round(52 * (r - 50), 2), o: 0}], {}, {})]), y, [CAS, "household_net_income"])
# 3. draws: carers in Scotland, singles and couples, on each old-style benefit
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
def nopay(homes): return [([{k: v for k, v in p.items() if k not in ("employment_income", "self_employment_income")} for p in people], b, h) for people, b, h in homes]
calc = pickle.load(open(sys.argv[2] + ".in", "rb")) if len(sys.argv) > 3 else None
OUT = AW + ["household_net_income", "marriage_allowance", "income_tax"]
for y in (2018, 2020, 2021, 2024, 2025, 2026, 2027):
    homes = draw(y, 170); R["homes", y] = homes; r = random.Random(y)
    a, z = sim(y, homes), sim(y, add(homes, lambda k, p: ZERO))
    R["calc", y] = get(a, y, OUT), get(z, y, OUT)
    PV = [PRE, LEG, NOE, NOW, CAS, SCS, "makes_marriage_allowance_election", "marriage_allowance"]
    pa, pz = get(a, y, PV, "person"), get(z, y, PV, "person"); R["person", y] = pa, pz
import json
pickle.dump(R, open(out, "wb"))
'''
SECOND = r'''
exec(open(sys_child).read().split("R = {}")[0].replace("root, out = sys.argv[1:]", "root, out = sys.argv[1:3]"))
data = pickle.load(open(sys.argv[3], "rb"))
OUT = AW + ["household_net_income"]
R = {}
for y in (2018, 2020, 2021, 2024, 2025, 2026, 2027):
    homes = data["homes", y]; pa, pz = data["person", y]; r = random.Random(7 * y); n = len(pa[PRE])
    s = pa[PRE] - pz[PRE]; s0 = pa[NOE] - pz[NOE]; sw = pa[NOW] - pz[NOW]
    # tax entered: a refund, a little more, a little less, or a round sum, for each person
    T = [round(float(r.choice([-300, -760, pa[PRE][k] + 150, max(0, pa[PRE][k] - 200), pa[PRE][k], 2500])), 2) for k in range(n)]
    f = [r.choice([0, .4, 1]) for _ in range(n)]
    L = [round(float(pa[LEG][k] * f[k]), 2) for k in range(n)]
    N = [round(float(max(0, pa[NOE][k] + r.choice([0, 120]))), 2) for k in range(n)]
    W = [round(float(max(0, pa[NOW][k] + r.choice([0, 120]))), 2) for k in range(n)]
    for tag, one, two in (
        ("entered tax, negatives in", lambda k: {PRE: T[k]}, lambda k: {PRE: T[k] - float(s[k])}),
        ("entered counted tax", lambda k: {LEG: L[k]}, lambda k: {LEG: L[k]}),
        ("entered tax and counted tax", lambda k: {PRE: T[k], LEG: min(max(T[k], 0), L[k])}, lambda k: {PRE: T[k] - float(s[k]), LEG: min(max(T[k], 0), L[k])}),
        ("entered tax without earnings", lambda k: {NOE: N[k]}, lambda k: {NOE: N[k] - float(s0[k])}),
        ("entered tax without wages and without earnings", lambda k: {NOE: N[k], NOW: W[k]}, lambda k: {NOE: N[k] - float(s0[k]), NOW: W[k] - float(sw[k])}),
    ):
        try: R[tag, y] = get(sim(y, add(homes, lambda k, p: one(k))), y, OUT), get(sim(y, add(homes, lambda k, p: {**two(k), **ZERO})), y, OUT)
        except Exception as e: R[tag, y] = repr(e)[:300]
pickle.dump(R, open(out, "wb"))
'''


def test_compare():
    top = Path(tempfile.mkdtemp())
    (top / "child.py").write_text(CHILD)
    (top / "second.py").write_text("import sys\nsys_child = %r\n" % str(top / "child.py") + SECOND)
    where = {"repair": ROOT}
    for name, sha in COMMITS.items():
        subprocess.run(["git", "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", sha], check=True, cwd=ROOT)
        subprocess.run(["git", "worktree", "add", "-q", "--detach", str(top / name), sha], check=True, cwd=ROOT)
        where[name] = top / name
    def launch(script, suffix, *more):
        ps = {}
        for name, path in where.items():
            env = {**os.environ, "PYTHONPATH": str(path), "OMP_NUM_THREADS": "1"}
            ps[name] = subprocess.Popen([sys.executable, str(top / script), str(path), str(top / f"{name}{suffix}.pkl"), *more], cwd=top, env=env, stdout=open(top / f"{name}{suffix}.txt", "w"), stderr=subprocess.STDOUT)
        for name, p in ps.items():
            if p.wait(): pytest.fail(name + (top / f"{name}{suffix}.txt").read_text()[-2500:])
        return {n: pickle.load(open(top / f"{n}{suffix}.pkl", "rb")) for n in where}
    D = launch("child.py", "")
    S = launch("second.py", "2", str(top / "repair.pkl"))
    M, Q, N = D["main"], D["bundle"], D["repair"]
    lines, equal = [], []
    short = {"income_tax": "tax", "income_tax_before_winter_fuel_payment_charge": "pre", "legacy_means_test_deducted_income_tax": "deducted", "pension_credit": "PC", "housing_benefit": "HB", "council_tax_benefit": "CTR", "household_net_income": "net", "carers_allowance_supplement": "CAS", "scottish_carer_supplement": "SCS"}
    for t in M["named"]:
        for n, X in (("main", M), ("bundle", Q), ("repair", N)):
            lines.append(f"{t} | {n} | " + " ".join(f"{short[v]}={x[0]:.2f}" for v, x in X["named"][t].items()))
    for k in N:
        if k[0] != "weeks": continue
        c, q = N[k]["carers_allowance_supplement"], Q[k]["carers_allowance_supplement"]
        first = lambda x: int(np.flatnonzero(x[:53] > 0)[0])
        lines.append(f"weeks {k[1]} care {k[2]}: first paid week bundle {first(q)} repair {first(c)}; full {q[52]:.2f}/{c[52]:.2f}; full year with overlap {q[53]:.2f}/{c[53]:.2f}; net main 10w {M[k]['household_net_income'][10]:.2f} repair {N[k]['household_net_income'][10]:.2f}")
    AW = ["income_support", "jsa_income", "esa_income", "pension_credit", "housing_benefit", "council_tax_benefit", "universal_credit", "tax_credits"]
    def pay(h): return any(p.get("employment_income", 0) or p.get("self_employment_income", 0) for p in h[0])
    def judge(tag, y, m, q, a, ref, homes, ma=None):
        same = max(float(np.abs(a[v] - q[v]).max()) for v in a)
        got = {v: int((a[v] > .01).sum()) for v in AW if v in a and (a[v] > .01).any()}
        for label, pick in (("no pay", lambda h: not pay(h)), ("pay", pay)):
            idx = np.array([pick(h) for h in homes])
            res = []
            for v in AW:
                if v not in a: continue
                dn, dm = np.abs(a[v] - ref[v]), np.abs(m[v] - ref[v])
                far, near = idx & (dn > dm + .02), idx & (dn < dm - .02)
                if far.any() or near.any() or (idx & (dn > .02)).any():
                    w = int(np.argmax(np.where(idx, dn - dm, -1e9)))
                    res.append(f"{v[:14]}: nearer {int(near.sum())} further {int(far.sum())} off {int((idx & (dn > .02)).sum())}" + (f" worst home{w} main {m[v][w]:.2f} new {a[v][w]:.2f} ref {ref[v][w]:.2f}" if far.any() else ""))
            if res or same > .005: lines.append(f"{tag} {y} {label} ({int(idx.sum())}) repair-bundle {same:.3f} " + "; ".join(res))
            else: equal.append(f"{tag} {y} {label} ({int(idx.sum())})")
        return got
    for y in (2018, 2020, 2021, 2024, 2025, 2026, 2027):
        homes = N["homes", y]; a, z = N["calc", y]; m = M["calc", y][0]; q = Q["calc", y][0]
        got = judge("calculated", y, m, q, a, z, homes)
        pa, pz = N["person", y]; e = pa["makes_marriage_allowance_election"] != pz["makes_marriage_allowance_election"]
        lines.append(f"  {y} awards {got} elections {int((pa['makes_marriage_allowance_election'] > 0).sum())} changed by the supplement {int(e.sum())}")
        for tag in sorted({k[0] for k in S["repair"]}):
            r = S["repair"][tag, y]; mm, qq = S["main"][tag, y], S["bundle"][tag, y]
            if any(isinstance(x, str) for x in (r, mm, qq)): lines.append(f"ERR {tag} {y} {[x if isinstance(x, str) else 'ok' for x in (mm, qq, r)]}"); continue
            judge(tag, y, mm[0], qq[0], r[0], r[1], homes)
    lines.append("ALL EQUAL TO THE REFERENCE: " + " | ".join(equal))
    out = []
    for l in lines: out += [l[i:i + 390] for i in range(0, len(l), 390)]
    Path(top / "all.txt").write_text("\n".join(out))
    pytest.fail("\n" + "\n".join(out[:58] if os.environ.get("PART") else out))
