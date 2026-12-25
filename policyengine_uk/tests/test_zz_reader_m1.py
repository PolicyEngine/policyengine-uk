"""Throwaway reader's table: made-up households only."""
import io, os, pickle, random, subprocess, sys, tempfile, warnings
from pathlib import Path
import numpy as np, pytest
from policyengine_uk import Simulation
warnings.filterwarnings("ignore")
LOC = [("LONDON", "MERTON"), ("SOUTH_EAST", "MAIDSTONE"), ("SOUTH_EAST", "OXFORD"), ("WALES", "CARDIFF"), ("SCOTLAND", "GLASGOW_CITY"), ("NORTHERN_IRELAND", "BELFAST")]
OUT = ["housing_benefit_applicable_income", "income_support_applicable_income", "pension_credit_income", "council_tax_reduction_applicable_income", "council_tax_reduction_working_age_applicable_income", "housing_benefit_net_earnings", "income_support_net_earnings", "council_tax_reduction_net_earnings", "housing_benefit", "pension_credit", "income_support", "simulated_council_tax_reduction_benunit", "council_tax_reduction_tax_deduction", "council_tax_reduction_working_age_unearned_income_tax", "income_tax", "household_net_income"]
KINDS = ["trust", "wpa", "scs", "annuity", "all", "bigwpa", "bigall"]

def receipts(kind, r):
    a = r.choice([1, 100, 500, 520, 2000, 9000])
    d = {}
    if kind in ("trust", "all", "bigall"):
        d.update(miscellaneous_income=a, part_2_capital_income=a, part_2_capital_income_disregarded=a, part_2_capital_value=r.choice([5000, 10000, 10001, 30000]))
    if kind == "annuity":
        d.update(private_pension_income=a, part_2_capital_income=a, part_2_capital_income_in_private_pension=a, part_2_capital_income_disregarded=a, part_2_capital_value=5000)
    if kind in ("wpa", "all"): d["widowed_parents_allowance"] = r.choice([1, 300, 520])
    if kind in ("bigwpa", "bigall"): d["widowed_parents_allowance"] = r.choice([521, 780, 781, 3000, 8000])
    if kind in ("scs", "all", "bigall"): d["scottish_carer_supplement"] = r.choice([100, 577, 2000])
    return d

def person(r, age):
    p = dict(age=age)
    if r.random() < .5: p["employment_income"] = r.choice([0, 260, 900, 5000, 12570, 16000, 30000, 52000, 101000])
    if r.random() < .2: p["self_employment_income"] = r.choice([-5000, 800, 7000, 15000])
    if r.random() < .5: p["private_pension_income"] = r.choice([0, 1000, 4000, 9000, 12570, 15000])
    if age >= 67: p["state_pension"] = r.choice([0, 4000, 9000, 11310, 12570, 13569])
    if r.random() < .15: p["property_income"] = r.choice([-2000, 900, 6000, 13000])
    if r.random() < .15: p["savings_interest_income"] = r.choice([300, 1500, 7000])
    if r.random() < .1: p["dividend_income"] = r.choice([300, 1500, 7000])
    if r.random() < .15: p["miscellaneous_income"] = r.choice([2, 500, 3000])
    if r.random() < .1: p["employment_income_tax_paid"] = r.choice([0, 100, 500, 3000])
    if r.random() < .1: p["pension_contributions"] = r.choice([500, 2000])
    return p

def build(seed, year, n):
    r = random.Random(seed); s = dict(people={}, benunits={}, households={}); info = []
    def add(tag, h, extra):
        loc, fams, rent, uc, ct, lodger = h; mem = []
        for f, people in enumerate(fams):
            ids = []
            for j, p in enumerate(people):
                q = dict(p)
                if f == 0 and j == extra[0]:
                    for k, v in extra[1].items(): q[k] = q.get(k, 0) + v
                name = f"{tag}_{f}_{j}"; s["people"][name] = {k: {year: v} for k, v in q.items()}; ids.append(name)
            unit = dict(members=ids, would_claim_uc={year: uc}, would_claim_pc={year: True}, would_claim_housing_benefit={year: True}, would_claim_council_tax_reduction={year: True}, would_claim_IS={year: True})
            if uc: unit["universal_credit"] = {year: 400}
            s["benunits"][f"{tag}b{f}"] = unit; mem += ids
        s["households"][f"{tag}h"] = dict(members=mem, region={year: loc[0]}, local_authority={year: loc[1]}, tenure_type={year: "RENT_FROM_COUNCIL"}, council_tax={year: ct}, rent={year: rent})
    for i in range(n):
        old = r.random() < .5; fams = []
        for f in range(r.choice([1, 1, 1, 2])):
            ages = [r.choice([68, 72, 80]) if (old or r.random() < .1) else r.choice([25, 45, 60]) for _ in range(r.choice([1, 2]))]
            fam = [person(r, a) for a in ages]
            if r.random() < .3: fam.append(dict(age=r.choice([3, 10])))
            fams.append(fam)
        h = (LOC[i % 6], fams, r.choice([0, 5000, 9000, 15000]), r.random() < .15, r.choice([1200, 2000]), False)
        kind = KINDS[(i // 6) % 7]; j = 0 if len(fams[0]) < 2 or fams[0][1]["age"] < 18 else r.choice([0, 1])
        rec = receipts(kind, r)
        add(f"a{i}", h, (j, {})); add(f"z{i}", h, (j, rec))
        info.append((LOC[i % 6][1], kind, old, len(fams), fams, j, rec))
    return s, info

def unit_values(sim, name, year, n, s):
    v = np.asarray(sim.calculate(name, year), dtype=float)
    ent = sim.tax_benefit_system.variables[name].entity.key
    if ent == "person": v = np.bincount(np.repeat(np.arange(len(s["benunits"])), [len(b["members"]) for b in s["benunits"].values()]), v)
    if ent == "household":
        k = [int(b[1:].split("b")[0]) * 2 + (b[0] == "z") for b in s["benunits"]]
        return v[k]
    return v


BASE = "24bd242a38fceac09213265a77a2c0311e5fe635"
RUNS = [(2015, 0), (2018, 0), (2022, 0), (2025, 0), (2026, 0), (2026, 1), (2029, 0)]
N = 168


def work(run):
    year, reform = run
    s, info = build(year * 10 + reform, year, N)
    kw = dict(reform={"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2026-01-01.2027-12-31": 6000}, "gov.dwp.housing_benefit.means_test.widowed_parents_allowance_disregard": {"2026-01-01.2027-12-31": 0}}) if reform else {}
    sim = Simulation(situation=s, **kw); M = {}; errs = []
    for name in OUT:
        try: M[name] = unit_values(sim, name, year, N, s)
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
    year, reform = run; s, info = build(year * 10 + reform, year, N)
    new, e1 = work(run); old, e0 = on_base(run, other_tree())
    units = list(s["benunits"]); pos = {u: i for i, u in enumerate(units)}
    out = [f"== {year} reform={reform} units={len(units)}"] + [f"head {x}" for x in e1] + [f"base {x}" for x in e0]
    for name in OUT:
        if name not in new or name not in old: continue
        d = new[name] - old[name]; plain = [i for i, u in enumerate(units) if u[0] == "a"]; sec = [i for i, u in enumerate(units) if u[0] == "z" and u.split("b")[-1] != "0"]
        ch = np.abs(d) > .02
        line = f"{name[:44]}: up {int((d > .02).sum())} max {d.max():.2f}; down {int((d < -.02).sum())} max {d.min():.2f}; without receipt changed {int(ch[plain].sum())}; second family changed {int(ch[sec].sum())}"
        if name in OUT[:8]:
            for lab, M in (("base", old), ("head", new)):
                bad = {}
                for i, (la, kind, ol, nf, fams, j, rec) in enumerate(info):
                    if kind.startswith("big") or reform: continue
                    for f in range(nf):
                        a, z = M[name][pos[f"a{i}b{f}"]], M[name][pos[f"z{i}b{f}"]]
                        if abs(a - z) > .02: bad.setdefault(kind if f == 0 else kind + "/2nd", []).append((round(z - a, 2), i))
                line += f" | {lab} moves:" + (" ".join(f"{k}={len(v)}[{min(v)[0]}..{max(v)[0]}#{min(v)[1]},{max(v)[1]}]" for k, v in bad.items()) or "none")
        out.append(line)
    # examples
    for name in ["housing_benefit", "pension_credit", "simulated_council_tax_reduction_benunit", "income_support", "household_net_income"]:
        if name not in new or name not in old: continue
        d = new[name] - old[name]
        for i in [int(np.argmin(d)), int(np.argmax(d))]:
            if abs(d[i]) < .02: continue
            u = units[i]; h, f = u[1:].split("b"); la, kind, ol, nf, fams, j, rec = info[int(h)]
            out.append(f"EX {name[:20]} {old[name][i]:.2f}->{new[name][i]:.2f} {u} {la[:6]} fam{f} rec@{j} {rec} | " + brief(fams[int(f)]))
    body = []
    for l in out:
        while len(l) > 385: body.append(l[:385]); l = "   " + l[385:]
        body.append(l)
    pytest.fail("\n".join(body), pytrace=False)
