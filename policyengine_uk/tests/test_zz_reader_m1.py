"""Throwaway reader's table: made-up households only."""
import os, pickle, random, subprocess, sys, tempfile, warnings
from pathlib import Path
import numpy as np, pytest
from policyengine_uk import Simulation
warnings.filterwarnings("ignore")
BASE = "51ad9b25968ab8a81e2997b0a155a5ba8caa1654"
SW = "gov.contrib.ubi_center.basic_income.interactions."
LOC = [("LONDON", "MERTON"), ("SOUTH_EAST", "MAIDSTONE"), ("SOUTH_EAST", "OXFORD"), ("LONDON", "WESTMINSTER"), ("WALES", "CARDIFF"), ("SCOTLAND", "GLASGOW_CITY"), ("NORTHERN_IRELAND", "BELFAST"), ("LONDON", "NEWHAM"), ("LONDON", "KINGSTON_UPON_THAMES")]
OUT = ["housing_benefit_applicable_income", "council_tax_reduction_applicable_income", "council_tax_reduction_working_age_applicable_income", "pension_credit_income", "income_support_applicable_income", "housing_benefit_net_earnings", "council_tax_reduction_net_earnings", "council_tax_reduction_tax_deduction", "housing_benefit", "simulated_council_tax_reduction_benunit", "pension_credit", "income_support", "universal_credit", "income_tax", "household_net_income"]
# year, counted, taxable, weekly flat reform
RUNS = [(2024, 0, 0, 0), (2024, 0, 1, 0), (2024, 1, 0, 0), (2024, 1, 1, 0), (2015, 0, 1, 0), (2019, 1, 0, 0), (2027, 0, 1, 1), (2027, 1, 1, 1)]
N = 180

def person(r, age, y):
    p = dict(age=age)
    if r.random() < .6: p["employment_income"] = r.choice([0, 260, 900, 5000, 12570, 17570, 30000, 52000, 101000])
    if r.random() < .2: p["self_employment_income"] = r.choice([-5000, 800, 7000, 15000])
    if r.random() < .4: p["private_pension_income"] = r.choice([0, 1000, 4000, 9000, 12570, 15000])
    p["state_pension"] = r.choice([0, 4000, 9000, 11310, 12570]) if age >= 67 else 0
    if r.random() < .15: p["property_income"] = r.choice([-2000, 900, 6000, 40000])
    if r.random() < .15: p["savings_interest_income"] = r.choice([300, 1500, 7000])
    if r.random() < .1: p["employment_income_tax_paid"] = r.choice([0, 100, 500, 3000])
    if r.random() < .1: p["pension_contributions"] = r.choice([500, 2000])
    return p

def homes(seed, year, flat):
    r = random.Random(seed); s = dict(people={}, benunits={}, households={}); info = []
    Y = lambda d: {k: {year: v} for k, v in d.items()}
    for i in range(N):
        old = r.random() < .5; fams = []
        for f in range(r.choice([1, 1, 1, 2])):
            ages = [r.choice([68, 72, 80]) if (old or r.random() < .1) else r.choice([25, 45, 60]) for _ in range(r.choice([1, 2]))]
            fam = [person(r, a, year) for a in ages]
            if r.random() < .3: fam.append(dict(age=r.choice([3, 10])))
            fams.append(fam)
        loc = LOC[i % len(LOC)]; rent = r.choice([0, 5000, 9000, 15000]); uc = r.random() < .12; ct = r.choice([1200, 2000])
        amt = r.choice([1, 500, 2000, 2000, 8000, 14000, 20000]); who = r.choice(["first", "all", "second"]) ; neg = r.random() < .04
        for tag in "az":
            mem = []
            for f, fam in enumerate(fams):
                ids = []
                for j, p in enumerate(fam):
                    q = dict(p); n = f"{tag}{i}_{f}_{j}"
                    if not flat: q["basic_income"] = 0 if tag == "a" else ((-amt if neg else amt) if (who == "all" or (who == "first") == (f == 0 and j == 0)) else 0)
                    elif tag == "a": q["basic_income"] = 0
                    s["people"][n] = Y(q); ids.append(n)
                unit = dict(would_claim_uc=uc, would_claim_pc=r.random() < 2, would_claim_housing_benefit=True, would_claim_council_tax_reduction=True, would_claim_IS=True)
                s["benunits"][f"{tag}{i}b{f}"] = dict(members=ids, **Y(unit)); mem += ids
            s["households"][f"{tag}{i}h"] = dict(members=mem, **Y(dict(region=loc[0], local_authority=loc[1], tenure_type="RENT_FROM_COUNCIL", council_tax=ct, rent=rent)))
        info.append(dict(la=loc[1], amt=-amt if neg else amt, who=who, uc=uc, fams=fams))
    return s, info

def work(run):
    year, cnt, tx, flat = run; s, info = homes(year * 10 + cnt * 2 + tx, year, flat); span = "2015-01-01.2030-12-31"
    ref = {SW + "include_in_means_tests": {span: bool(cnt)}, SW + "include_in_taxable_income": {span: bool(tx)}}
    if flat: ref["gov.contrib.ubi_center.basic_income.amount.flat"] = {span: 100}
    sim = Simulation(situation=s, reform=ref); M = {}; errs = []; bu = [len(b["members"]) for b in s["benunits"].values()]; hh = {b: j for j, h in enumerate(s["households"].values()) for b in h["members"]}
    for name in OUT + ["basic_income", "council_tax_reduction_devolved_working_age", "housing_benefit_pension_age_regulations_apply"]:
        try:
            v = np.asarray(sim.calculate(name, year), dtype=float); ent = sim.tax_benefit_system.variables[name].entity.key
            if ent == "person": v = np.bincount(np.repeat(np.arange(len(bu)), bu), v)
            if ent == "household": v = v[[hh[b["members"][0]] for b in s["benunits"].values()]]
            M[name] = v
        except Exception as e: errs.append(f"no {name} {type(e).__name__} {str(e)[:150]}")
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


def brief(people):
    return "; ".join(",".join(f"{k[:14]}={v}" for k, v in p.items()) for p in people)


@pytest.mark.parametrize("run", RUNS)
def test_table(run):
    year, cnt, tx, flat = run; s, info = homes(year * 10 + cnt * 2 + tx, year, flat); new, e1 = work(run); old, e0 = on_base(run, other_tree())
    units = list(s["benunits"]); pos = {u: j for j, u in enumerate(units)}; A = np.array([j for j, u in enumerate(units) if u[0] == "a"]); Z = np.array([pos["z" + units[j][1:]] for j in A]); I = [info[int(units[j][1:].split("b")[0])] for j in A]; fam = [int(units[j].split("b")[1]) for j in A]
    out = [f"== {year} counted={cnt} taxable={tx} flat={flat} units={len(units)}"] + [f"head {x}" for x in e1] + [f"base {x}" for x in e0]
    pay = new["basic_income"][Z]; extra = new["income_tax"][Z] - new["income_tax"][A]
    for name in OUT:
        if name not in new or name not in old: continue
        d = new[name] - old[name]; line = f"{name[:42]}: no-BI changed {int((np.abs(d[A]) > .005).sum())}; with BI up {int((d[Z] > .005).sum())} max {d[Z].max():.2f} down {int((d[Z] < -.005).sum())} min {d[Z].min():.2f}"
        if name in OUT[:7]:
            for lab, M in (("base", old), ("head", new)):
                g = M[name][Z] - M[name][A]; same = np.abs(g) < .03; full = np.abs(g - pay) < .03; net = np.abs(g - pay + extra) < .03; paid = np.abs(pay) > 0
                rest = np.flatnonzero(paid & ~same & ~full & ~net)
                line += f" | {lab} paid {int(paid.sum())}: same {int((paid & same).sum())} +pay {int((paid & ~same & full).sum())} +pay-tax {int((paid & ~same & ~full & net).sum())} other {len(rest)}"
        out.append(line)
    n = 0
    for name in OUT[:2]:
        g = new[name][Z] - new[name][A]; want = pay * cnt; tol = np.abs(extra) * cnt
        for j in np.flatnonzero((np.abs(pay) > 0) & ((g > want + .03) | (g < want - tol - .03))):
            if new[name][Z][j] < .01 and new[name][A][j] < .01: continue
            n += 1
            if n <= 8: out.append(f"ODD {name[:20]} noBI {new[name][A][j]:.2f} BI {new[name][Z][j]:.2f} base {old[name][Z][j]:.2f} pay {pay[j]:.0f} extra tax {extra[j]:.2f} pcage {new['housing_benefit_pension_age_regulations_apply'][A][j]:.0f} fam{fam[j]} {I[j]['la'][:8]} {I[j]['who']} uc{I[j]['uc']} " + "; ".join(",".join(f"{k[:12]}={v}" for k, v in p.items() if v) for p in I[j]["fams"][fam[j]]))
    out.append(f"ODD total {n}")
    for name in ["housing_benefit", "simulated_council_tax_reduction_benunit"]:
        d = new[name] - old[name]
        for j in {int(np.argmin(d)), int(np.argmax(d))}:
            if abs(d[j]) > .005:
                u = units[j]; q = info[int(u[1:].split("b")[0])]; out.append(f"EX {name[:15]} {old[name][j]:.2f}->{new[name][j]:.2f} {u} {q['la']} amt{q['amt']} {q['who']} " + "; ".join(",".join(f"{k[:12]}={v}" for k, v in p.items() if v) for p in q["fams"][int(u.split("b")[1])]))
    body = []
    for l in out:
        while len(l) > 385: body.append(l[:385]); l = "   " + l[385:]
        body.append(l)
    pytest.fail("\n".join(body), pytrace=False)


def test_edges():
    """Wages of £260 beside a counted, taxed payment; IS and PC beside an excluded one."""
    out = []; span = "2026-01-01.2026-12-31"
    for cnt, tx in ((True, True), (True, False), (False, True)):
        ppl = [dict(age=60, employment_income=260, basic_income=b) for b in (0, 14000)] + [dict(age=72, employment_income=260, private_pension_income=0, basic_income=b) for b in (0, 14000)] + [dict(age=60, private_pension_income=12570, basic_income=b) for b in (0, 2000)] + [dict(age=72, private_pension_income=12570, basic_income=b) for b in (0, 2000)]
        s = dict(people={}, benunits={}, households={})
        for i, p in enumerate(ppl):
            s["people"][f"p{i}"] = {k: {2026: v} for k, v in {**p, "state_pension": 0}.items()}
            s["benunits"][f"b{i}"] = dict(members=[f"p{i}"], would_claim_uc={2026: False}, would_claim_pc={2026: False})
            s["households"][f"h{i}"] = dict(members=[f"p{i}"], region={2026: "LONDON"}, local_authority={2026: "MERTON"}, rent={2026: 9000}, tenure_type={2026: "RENT_FROM_COUNCIL"})
        sim = Simulation(situation=s, reform={SW + "include_in_means_tests": {span: cnt}, SW + "include_in_taxable_income": {span: tx}})
        for v in ("income_tax", "housing_benefit_net_earnings", "housing_benefit_applicable_income", "council_tax_reduction_applicable_income", "pension_credit_income", "income_support_applicable_income"):
            out.append(f"counted {cnt} taxed {tx} {v}: {[round(float(x), 2) for x in sim.calculate(v, 2026)]}")
    pytest.fail("\n".join(out), pytrace=False)
