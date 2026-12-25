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
OUT = ["working_tax_credit","is_WTC_eligible","WTC_disabled_element","WTC_severely_disabled_element","child_tax_credit","housing_benefit","council_tax_benefit","universal_credit","income_support","esa_income","jsa_income","pension_credit","tax_free_childcare","extended_childcare_entitlement","targeted_childcare_entitlement","free_school_meals","benefit_cap_reduction","income_tax","household_net_income"]
#        basic dis  30h  2nd  lone severe threshold
LAW = {2015:(1960,2970,810,2010,2010,1275),2016:(1960,2970,810,2010,2010,1275),2017:(1960,3000,810,2010,2010,1290),2018:(1960,3090,810,2010,2010,1330),2019:(1960,3165,810,2010,2010,1365),2020:(3040,3220,825,2045,2045,1390),2021:(2005,3240,830,2060,2060,1400),2022:(2070,3345,860,2125,2125,1445),2023:(2280,3685,950,2340,2340,1595),2024:(2435,3935,1015,2500,2500,1705),2025:None,2026:None}
A = "armed_forces_independence_payment"
def adult(r):
    p = {"age": r.choice([18,20,22,24,25,30,40,55,59,60,63]), "hours_worked": r.choice([0,8,15,15.9,16,20,24,29,30,40])*52}
    if p["hours_worked"]: p["employment_income"] = r.choice([500, 2000, 4000, 9000, 15000, 28000])
    k = r.random()
    if k < .5:
        w = r.choice(["pipdl","pipm","dlac","dlam","aa","afip","none","neg","sda","esa"])
        p.update({"pipdl": {"pip_dl_category": r.choice(["STANDARD","ENHANCED"])}, "pipm": {"pip_m_category": "STANDARD"}, "dlac": {"dla_sc_category": r.choice(["LOWER","MIDDLE","HIGHER"])}, "dlam": {"dla_m_category": "LOWER"}, "aa": {"attendance_allowance": 3000}, "afip": {A: 7000}, "none": {}, "neg": {"attendance_allowance": -5}, "sda": {"sda_reported": 1}, "esa": {"esa_contrib_reported": 3000}}[w])
    if r.random() < .15: p["is_disabled_for_benefits"] = True
    if r.random() < .15: p["meets_wtc_schedule_1"] = False
    return p
def award(p): return any(k in p for k in ("pip_dl_category","pip_m_category","dla_sc_category","dla_m_category",A)) or p.get("attendance_allowance", 0) > 0
def severe(p): return p.get("pip_dl_category") == "ENHANCED" or p.get("dla_sc_category") == "HIGHER" or A in p
def home(r, year):
    fams = []
    for _ in range(r.choice([1,1,1,2])):
        ps = [adult(r)]
        if r.random() < .5: ps.append(adult(r))
        claims = r.random() < .85
        if claims: ps[0]["working_tax_credit_reported"] = 1; ps[0]["child_tax_credit_reported"] = 1
        if r.random() < .4:
            c = {"age": r.choice([2, 7, 12])}
            if r.random() < .3: c["dla_sc_category"] = "MIDDLE"
            ps.append(c)
        fams.append({"people": ps, "facts": {"would_claim_uc": False, "would_claim_uc_at_legacy_closure": False, "would_claim_WTC": True, "would_claim_CTC": True, "would_claim_housing_benefit": r.random() < .6, "would_claim_council_tax_reduction": r.random() < .6}})
        if r.random() < .3: ps[0]["housing_benefit_reported"] = 1
    rent = r.choice([0, 6000, 9000])
    return {"families": fams, "facts": {"region": r.choice(["LONDON","SOUTH_EAST","WALES","SCOTLAND","NORTHERN_IRELAND"]), "rent": rent, "tenure_type": "RENT_FROM_COUNCIL" if rent else "OWNED_OUTRIGHT", "council_tax": 1500}}
def law(f, year):
    """eligible, disability element, full maximum (no childcare)"""
    if not LAW[year]: return 0, 0, 0
    ad = [p for p in f["people"] if p["age"] >= 18]; kid = len(ad) < len(f["people"])
    if not ad[0].get("working_tax_credit_reported"): return 0, 0, 0
    h = [p["hours_worked"]/52 for p in ad]
    dis = [(award(p) or p.get("is_disabled_for_benefits", False)) and p.get("meets_wtc_schedule_1", True) and x >= 16 for p, x in zip(ad, h)]
    inc = [award(p) or "sda_reported" in p or "esa_contrib_reported" in p for p in ad]
    ok = any(dis) or any(p["age"] >= 60 and x >= 16 for p, x in zip(ad, h))
    if not kid: ok |= any(p["age"] >= 25 and x >= 30 for p, x in zip(ad, h))
    elif len(ad) == 1: ok |= h[0] >= 16
    else: ok |= (max(h) >= 16 and sum(h) >= 24) or (h[0] >= 16 and inc[1]) or (h[1] >= 16 and inc[0])
    if not ok: return 0, 0, 0
    b, d, t, s, l, v = LAW[year]
    thirty = max(h) >= 30 or (kid and sum(h) >= 30 and max(h) >= 16)
    return 1, d*sum(dis), b + d*sum(dis) + t*thirty + (s if len(ad) == 2 else l if kid else 0) + v*sum(map(severe, ad))
def show(h):
    return " + ".join("{" + "; ".join(",".join(f"{k.replace('_reported','').replace('_category','').replace('armed_forces_independence_payment','AFIP')}={v}" for k, v in p.items() if v != 0) for p in f["people"]) + "}" for f in h["families"]) + " @" + ",".join(f"{v}" for v in h["facts"].values())
@pytest.mark.parametrize("years", [[2015,2016,2017],[2018,2019,2020],[2021,2022,2023],[2024,2025,2026]])
def test_compare(years):
    blocks = {str(y): {"year": y, "homes": [home(random.Random(f"{y}-{i}"), y) for i in range(220)]} for y in years}
    m, b = both({"blocks": blocks, "outputs": OUT}, str(years[0]))
    lines = [f"ZZ {years} missing main {m['missing']} branch {b['missing']}"]
    for key, block in blocks.items():
        M, B = m["out"][key], b["out"][key]; y = int(key); kinds = collections.Counter(); ex = {}
        bad = {"m": 0, "b": 0}; badmax = []; n = 0; gain = lose = 0; best = (0, ""); worst = (0, "")
        for i, h in enumerate(block["homes"]):
            L = [law(f, y) for f in h["families"]]; e, d, x = map(sum, zip(*L))
            for t, O in (("m", M), ("b", B)):
                if abs(O["is_WTC_eligible"][i]-e) > .01 or (e and abs(O["WTC_disabled_element"][i]-d) > .5): bad[t] += 1; (badmax.append(("B", e, d, O["is_WTC_eligible"][i], O["WTC_disabled_element"][i], show(h))) if t == "b" else None)
            if len(L) == 1 and e and sum(p.get("employment_income", 0) + 0 for p in h["families"][0]["people"]) <= 4000:
                n += 1
                if abs(B["working_tax_credit"][i]-x) > .5: badmax.append(("MAX", x, B["working_tax_credit"][i], show(h)))
            dd = {v: round(B[v][i]-M[v][i], 2) for v in B if v in M and abs(B[v][i]-M[v][i]) > .02}
            if not dd: continue
            z = dd.get("household_net_income", 0); gain += z > .02; lose += z < -.02
            if z > best[0]: best = (z, show(h))
            if z < worst[0]: worst = (z, f"{dd} {show(h)}")
            kinds["+".join(v + ("^" if q > 0 else "v") for v, q in dd.items() if v not in ("household_net_income","is_WTC_eligible","WTC_disabled_element","WTC_severely_disabled_element"))] += 1
        lines.append(f"ZZ {key}: homes 220 changed {sum(kinds.values())} gain {gain} lose {lose}; eligibility/element differs from my law: main {bad['m']} branch {bad['b']}; full award checked {n}, wrong {sum(q[0]=='MAX' for q in badmax)}")
        lines.append("ZZ   " + "; ".join(f"{c} {k}" for k, c in kinds.most_common(12)))
        lines.append(f"ZZ   best {best}"); 
        if worst[0]: lines.append(f"ZZ   worst {worst}")
        for q in badmax[:3]: lines.append(f"ZZ   {q}")
    pytest.fail("\n".join(l[:390] for l in lines))
def test_claims():
    C = {"would_claim_uc": False, "would_claim_uc_at_legacy_closure": False}
    def H(*ps): 
        ps = [dict(p) for p in ps]; ps[0]["working_tax_credit_reported"] = 1
        return {"families": [{"people": ps, "facts": C}], "facts": {"region": "LONDON"}}
    S = {"pip_dl_category": "STANDARD"}; E = {"pip_dl_category": "ENHANCED"}
    w = lambda a, h, i, **k: {"age": a, "hours_worked": h*52, "employment_income": i, **k}
    L = {"single 40 16h 7000 std": H(w(40,16,7000,**S)), "single 22 30h 7000 std": H(w(22,30,7000,**S)), "couple 16h each enh": H(w(40,16,3500,**E), w(40,16,3500,**E)), "couple aged 22 30h each enh": H(w(22,30,3500,**E), w(22,30,3500,**E)), "single 40 30h already": H(w(40,30,7000,**S))}
    m, b = both({"blocks": {"2024": {"year": 2024, "homes": list(L.values())}}, "outputs": OUT}, "claims")
    pytest.fail("\n".join(f"ZZC {n}: {m['out']['2024']['working_tax_credit'][i]} > {b['out']['2024']['working_tax_credit'][i]}" for i, n in enumerate(L)))
