"""Throwaway reader's table: made-up households only."""
import os, pickle, random, subprocess, sys, tempfile, warnings
from fractions import Fraction as F
from math import floor
from pathlib import Path
import numpy as np, pytest
from policyengine_uk import Simulation
warnings.filterwarnings("ignore")
BASE = "24bd242a38fceac09213265a77a2c0311e5fe635"
REG = ["SOUTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "LONDON"]
OUT = ["housing_benefit_non_dep_deductions", "housing_benefit_eligible_rent", "housing_benefit", "uc_eligible_rent", "uc_non_dep_deductions", "universal_credit", "council_tax_reduction_non_dep_deductions", "simulated_council_tax_reduction_benunit", "pension_credit", "bedroom_tax", "household_net_income"]
RUNS = [(2015, 0), (2019, 0), (2024, 0), (2026, 0), (2026, 1), (2030, 0)]
N = 200
MODES = ["family", "family", "family", "personal", "short", "missing", "none", "both", "negative", "zero", "pence", "lodger", "other", "headonly"]

def homes(seed, year):
    r = random.Random(seed); s = dict(people={}, benunits={}, households={}); info = []
    Y = lambda d: {k: {year: v} for k, v in d.items()}
    for i in range(N):
        mode = MODES[i % len(MODES)]; k = r.choice([1, 2, 2, 2, 3, 4]); bill = r.choice([3000, 5200, 9000, 12000, 14999, 20000]); mem = []
        w = [r.choice([1, 1, 2, 3, 7]) for _ in range(k)]
        rents = [bill * x // sum(w) for x in w]; rents[-1] = bill - sum(rents[:-1])
        if mode == "pence":
            rents = [round(bill * x / sum(w), 2) for x in w]; rents[-1] = round(bill - sum(rents[:-1]), 2)
        if mode == "zero" and k > 1: rents[-1] += rents[0]; rents[0] = 0
        if mode == "negative" and k > 1: rents[0] -= 20000; rents[-1] += 20000
        if mode == "short": rents[0] = rents[0] * .5
        old = [r.random() < .3 for _ in range(k)]; couple = [r.random() < .3 for _ in range(k)]; son = [r.random() < .2 for _ in range(k)]
        for f in range(k):
            ids = [f"t{i}_{f}_0"]; per = {}
            p = dict(age=r.choice([68, 75]) if old[f] else r.choice([30, 45, 60]), is_household_head=f == 0, is_liable_for_household_rent=True, employment_income=r.choice([0, 0, 0, 6000, 15000]))
            if mode in ("personal", "both"): p["personal_rent"] = rents[f]
            lod = 0
            if mode == "lodger" and f == 1: lod = 2000; p["rent_paid_as_lodger"] = lod
            s["people"][ids[0]] = Y(p)
            if couple[f]:
                ids.append(f"t{i}_{f}_1"); s["people"][ids[1]] = Y(dict(age=r.choice([30, 60, 72]), is_household_head=False, is_liable_for_household_rent=r.random() < .5))
            if son[f]:
                ids.append(f"t{i}_{f}_2"); s["people"][ids[-1]] = Y(dict(age=17, is_household_head=False, is_liable_for_household_rent=False))
            b = dict(would_claim_uc=False, would_claim_pc=True, would_claim_housing_benefit=True, would_claim_council_tax_reduction=True)
            if mode in ("family", "short", "negative", "zero", "pence", "lodger", "other", "both") or (mode == "missing" and f) or (mode == "headonly" and f == 0): b["benunit_rent"] = rents[f] + lod
            s["benunits"][f"t{i}_{f}"] = dict(members=ids, **Y(b)); mem += ids
        nd = r.choice([1, 1, 2]); res = "EVERY_JOINT_OCCUPIER"
        if mode == "other": res = r.choice(["HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS"])
        for q in range(nd):
            n = f"n{i}_{q}"; s["people"][n] = Y(dict(age=r.choice([24, 30, 50]), is_household_head=False, is_liable_for_household_rent=False, employment_income=r.choice([0, 0, 9000, 14000, 21000, 30000])))
            s["benunits"][n] = dict(members=[n], **Y(dict(non_dependant_normally_resides_with=res, would_claim_uc=False))); mem.append(n)
        s["households"][f"h{i}"] = dict(members=mem, **Y(dict(rent=bill, region=REG[i % 5], tenure_type="RENT_FROM_COUNCIL", council_tax=1500)))
        info.append(dict(i=i, mode=mode, k=k, bill=bill, rents=rents, old=old, couple=couple, nd=nd, res=res, reg=REG[i % 5]))
    return s, info

def work(run):
    year, reform = run; s, info = homes(year * 10 + reform, year)
    kw = dict(reform={"gov.dwp.housing_benefit.non_dep_deduction.amount[0].amount": {"2026-01-01.2027-12-31": 33.33}}) if reform else {}
    try: sim = Simulation(situation=s, **kw)
    except Exception as e:
        if not reform: raise
        sim = Simulation(situation=s)
    M = {}; errs = []; bu = [len(b["members"]) for b in s["benunits"].values()]; hh = {b: j for j, h in enumerate(s["households"].values()) for b in h["members"]}
    for name in OUT:
        try:
            v = np.asarray(sim.calculate(name, year), dtype=float); ent = sim.tax_benefit_system.variables[name].entity.key
            if ent == "person": v = np.bincount(np.repeat(np.arange(len(bu)), bu), v)
            if ent == "household": v = v[[hh[b["members"][0]] for b in s["benunits"].values()]]
            M[name] = v
        except Exception as e: errs.append(f"no {name} {type(e).__name__} {str(e)[:150]}")
    try: M["ind"] = np.bincount(np.repeat(np.arange(len(bu)), bu), np.asarray(sim.calculate("household_benefits_individual_non_dep_deduction", year), dtype=float))
    except Exception as e: errs.append(f"no ind {str(e)[:150]}")
    return M, errs

def other_tree():
    d = tempfile.mkdtemp(); u = "https://github.com/PolicyEngine/policyengine-uk.git"
    subprocess.run(["git", "init", "-q", d], check=True)
    subprocess.run(["git", "-C", d, "fetch", "-q", "--depth", "1", u, BASE], check=True)
    subprocess.run(["git", "-C", d, "checkout", "-q", "FETCH_HEAD"], check=True)
    return d

def on_base(run, d):
    code = "import sys,pickle,importlib.util as u,policyengine_uk;assert policyengine_uk.__file__.startswith(sys.argv[2]),policyengine_uk.__file__;sp=u.spec_from_file_location('w',sys.argv[1]);m=u.module_from_spec(sp);sp.loader.exec_module(m);o=m.work(eval(sys.argv[3]));open(sys.argv[4],'wb').write(pickle.dumps(o))"
    out = tempfile.mktemp()
    r = subprocess.run([sys.executable, "-W", "ignore", "-c", code, __file__, os.path.realpath(d), repr(run), out], cwd=d, env={**os.environ, "PYTHONPATH": os.path.realpath(d)}, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    return pickle.loads(Path(out).read_bytes())

@pytest.mark.parametrize("run", RUNS)
def test_table(run):
    year, reform = run; s, info = homes(year * 10 + reform, year); new, e1 = work(run); old, e0 = on_base(run, other_tree())
    units = list(s["benunits"]); pos = {u: j for j, u in enumerate(units)}; home = [int(u[1:].split("_")[0]) for u in units]
    out = [f"== {year} reform={reform} units={len(units)}"] + [f"head {x}" for x in e1] + [f"base {x}" for x in e0]
    for name in OUT:
        if name not in new or name not in old: continue
        d = new[name] - old[name]; by = {}
        for j in np.flatnonzero(np.abs(d) > .005): by.setdefault(info[home[j]]["mode"], []).append(d[j])
        out.append(f"{name[:40]}: up {int((d > .005).sum())} max {d.max():.2f} down {int((d < -.005).sum())} min {d.min():.2f} | " + " ".join(f"{m}={len(v)}" for m, v in by.items()))
    # own sum: each non-dependant's weekly charge times the family's rent over the bill, half up
    miss = []; good = 0
    for h in info:
        if h["mode"] not in ("family", "zero", "pence", "personal", "lodger", "both") or h["k"] < 2: continue
        ch = [new["ind"][pos[f"n{h['i']}_{q}"]] for q in range(h["nd"])] if "ind" in new else None
        if ch is None: break
        for f in range(h["k"]):
            exp = sum(floor(F(round(c * 100 / 52)) * F(round(h["rents"][f] * 100), round(h["bill"] * 100)) + F(1, 2)) * .52 for c in ch)
            got = new["housing_benefit_non_dep_deductions"][pos[f"t{h['i']}_{f}"]]; was = old["housing_benefit_non_dep_deductions"][pos[f"t{h['i']}_{f}"]]
            if got == 0 and exp > .005: continue  # not a claim, or an exempt claimant
            if abs(got - exp) > .02: miss.append(f"{h['mode']} h{h['i']} f{f} k{h['k']} {h['reg'][:5]} bill{h['bill']} rents{h['rents']} old{h['old'][f]} cpl{h['couple'][f]} ch{[round(c / 52, 2) for c in ch]} got{got:.2f} exp{exp:.2f} base{was:.2f}")
            else: good += 1
    out.append(f"OWN SUM agree {good} differ {len(miss)}"); out += miss[:7]
    d = new["housing_benefit"] - old["housing_benefit"]
    for j in {int(np.argmin(d)), int(np.argmax(d))}: out.append(f"EX hb {old['housing_benefit'][j]:.2f}->{new['housing_benefit'][j]:.2f} {units[j]} {info[home[j]]}")
    body = []
    for l in out:
        while len(l) > 385: body.append(l[:385]); l = "   " + l[385:]
        body.append(l)
    pytest.fail("\n".join(body), pytrace=False)
