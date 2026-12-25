import json, os, subprocess, sys, fcntl, collections
from pathlib import Path
import pytest
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MAIN = "df7b86a87aa5a6c5848e5464753f21a9076cd83e"

def main_tree():
    t = Path("/tmp/zz_main_tree")
    with open("/tmp/zz_main.lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        if not (t / "ok").exists():
            subprocess.run(["git", "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", MAIN], cwd=ROOT, check=True)
            subprocess.run(["git", "worktree", "add", "-f", "--detach", str(t), MAIN], cwd=ROOT, check=True)
            (t / "ok").write_text("ok")
    return t

def run(tree, job, tag):
    j = Path(f"/tmp/zz_{tag}.json"); o = Path(f"/tmp/zz_{tag}_{'m' if tree != ROOT else 'b'}.out")
    j.write_text(json.dumps(job))
    env = dict(os.environ, PYTHONPATH=str(tree), TREE=str(tree))
    d = Path(f"/tmp/zz_driver_{tag}.py"); d.write_text((HERE / "zz_driver.txt").read_text())
    r = subprocess.run([sys.executable, str(d), str(j), str(o)], cwd="/tmp", env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(o.read_text())

def both(job, tag):
    m = run(main_tree(), job, tag); b = run(ROOT, job, tag)
    return m, b

def show(home):
    s = []
    for f in home["families"]:
        s.append("{" + "; ".join(",".join(f"{k}={v}" for k, v in p.items() if v not in (0, False, 0.0)) for p in f["people"]) + "|" + ",".join(f"{k}={v}" for k, v in f.get("facts", {}).items()) + "}")
    return " + ".join(s) + " @" + ",".join(f"{k}={v}" for k, v in home["facts"].items())
import random
OUT = ["income_support_applicable_income","income_support","income_support_entitlement","sda","carers_allowance","carer_support_payment","scottish_carer_supplement","housing_benefit","council_tax_benefit","child_tax_credit","working_tax_credit","universal_credit","pension_credit","targeted_childcare_entitlement","free_school_meals","benefit_cap_reduction","healthy_start","scottish_child_payment","income_tax","household_net_income"]
UNT = ["iidb_reported","maternity_allowance_reported","afcs_reported","war_widows_pension_reported"]; TAX = ["incapacity_benefit_reported","jsa_contrib_reported","esa_contrib_reported","widowed_parents_allowance_reported"]
AM = [0, 1, 100, 519, 520, 521, 1000, 1040, 2000, 5000]
def adult(r, neg):
    p = {"age": r.choice([22,30,35,45,55])}
    for v in UNT:
        if r.random() < .3: p[v] = r.choice(AM + ([-50] if neg else []))
    for v in TAX:
        if r.random() < (.25 if v.startswith("wid") else .08): p[v] = r.choice(AM[:-1])
    if r.random() < .08: p["sda_reported"] = 1
    if r.random() < .15: p["dla_sc_category"] = "MIDDLE"
    if r.random() < .1: p["private_pension_income"] = 700
    return p
def home(r, year, neg):
    fams = []
    for _ in range(r.choice([1,1,1,2])):
        ps = [adult(r, neg)]; ps[0]["income_support_reported"] = 4000
        if r.random() < .35:
            ps.append(dict(adult(r, neg), age=ps[0]["age"]+1))
        if len(ps) == 2 or r.random() < .2: ps[0].update({"care_hours": 40, "carers_allowance_reported": 1, "would_claim_carers_allowance": True})
        if "care_hours" not in ps[0] or r.random() < .5:
            c = {"age": r.choice([1, 3, 4])}
            if r.random() < .3: c["afcs_reported"] = 3000
            if r.random() < .1: c["iidb_reported"] = 700
            ps.append(c)
        fams.append({"people": ps, "facts": {"would_claim_IS": True, "would_claim_uc": False, "would_claim_uc_at_legacy_closure": False, "would_claim_housing_benefit": r.random() < .6, "would_claim_council_tax_reduction": r.random() < .6}})
    rent = r.choice([0, 6000])
    return {"families": fams, "facts": {"region": r.choice(["LONDON","SOUTH_EAST","WALES","SCOTLAND","NORTHERN_IRELAND"]), "rent": rent, "tenure_type": "RENT_FROM_COUNCIL" if rent else "OWNED_OUTRIGHT", "council_tax": 1500}}
def show(h):
    return " + ".join("{" + "; ".join(",".join(f"{k.replace('_reported','').replace('_category','')}={v}" for k, v in p.items() if v != 0) for p in f["people"]) + "}" for f in h["families"]) + " @" + ",".join(f"{v}" for v in h["facts"].values())
def law(h):
    """countable income without carer benefits and SDA (added from the run), Great Britain: SI 1987/1967 reg 40, Sch 9 paras 16, 36"""
    tot = 0
    for f in h["families"]:
        inc = dis = 0
        for p in f["people"]:
            if p["age"] < 18: continue
            inc += sum(p.get(v, 0) for v in UNT + TAX) + p.get("private_pension_income", 0)
            dis += sum(min(p.get(v, 0), 520) for v in ("afcs_reported","war_widows_pension_reported","widowed_parents_allowance_reported"))
        tot += inc - min(dis, 1040)
    return tot
@pytest.mark.parametrize("years", [[2015,2016,2017],[2018,2019,2020],[2021,2022,2023],[2024,2025,2026]])
def test_compare(years):
    blocks = {}
    for y in years:
        blocks[str(y)] = {"year": y, "homes": [home(random.Random(f"{y}-{i}"), y, False) for i in range(200)]}
        blocks[f"{y}neg"] = {"year": y, "homes": [home(random.Random(f"n{y}-{i}"), y, True) for i in range(60)]}
    m, b = both({"blocks": blocks, "outputs": OUT}, str(years[0]))
    lines = [f"ZZ {years} missing main {m['missing']} branch {b['missing']}"]
    for key, block in blocks.items():
        M, B = m["out"][key], b["out"][key]; kinds = collections.Counter(); bad = {"b": 0, "m": 0}; ni = 0; ex = []; n = 0; up = []; worst = (0, "")
        for i, h in enumerate(block["homes"]):
            N = h["facts"]["region"] == "NORTHERN_IRELAND"
            d = {v: round(B[v][i]-M[v][i], 2) for v in B if v in M and abs(B[v][i]-M[v][i]) > .02}
            if N and d: ni += 1
            if not N and "neg" not in key:
                n += 1
                for t, O in (("b", B), ("m", M)):
                    want = law(h) + O["sda"][i] + O["carers_allowance"][i] + O["carer_support_payment"][i] + O["scottish_carer_supplement"][i]
                    if abs(want - O["income_support_applicable_income"][i]) > .06:
                        bad[t] += 1
                        if t == "b": ex.append((round(want,2), O["income_support_applicable_income"][i], show(h)))
            if d:
                z = d.get("household_net_income", 0)
                if z > .02: up.append((z, d, show(h)))
                if z < worst[0]: worst = (z, f"{ {k: v for k, v in d.items() if k != 'income_support_applicable_income'} } {show(h)}")
                kinds["+".join(v + ("^" if q > 0 else "v") for v, q in d.items() if v not in ("household_net_income","income_support_applicable_income","income_support_entitlement"))] += 1
        lines.append(f"ZZ {key}: homes {len(block['homes'])} changed {sum(kinds.values())} NI changed {ni} net gain {len(up)}; countable income differs from my law, {n} GB homes: main {bad['m']} branch {bad['b']}")
        if "neg" not in key: lines.append("ZZ   " + "; ".join(f"{c} {k}" for k, c in kinds.most_common(9)))
        if worst[0] and key in ("2015","2024"): lines.append(f"ZZ   worst {worst}")
        for q in ex[:2]: lines.append(f"ZZ   {q}")
        for q in up[:1]: lines.append(f"ZZ   UP {q}")
    pytest.fail("\n".join(l[:390] for l in lines))
