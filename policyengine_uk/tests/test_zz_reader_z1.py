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
OUT = ["armed_forces_independence_payment","pip","dla","attendance_allowance","adult_disability_payment","child_disability_payment","pension_credit","housing_benefit","universal_credit","council_tax_benefit","carers_allowance","carer_support_payment","income_support","esa_income","jsa_income","child_tax_credit","working_tax_credit","tax_free_childcare","extended_childcare_entitlement","cost_of_living_support_payment","benefit_cap_reduction","income_tax","household_net_income"]
DIS = ["armed_forces_independence_payment","pip","dla","adult_disability_payment","child_disability_payment"]
def person(r, year, mode):
    age = r.choice([19,25,33,40,50,60,64,66,70,80]) if mode != "child" else r.choice([3,8,12,15,16,17])
    p = {"age": age}
    if r.random() < .55: p["armed_forces_independence_payment"] = r.choice([100, 3000, 7000, 7259.2, 10119.2, 10119.2, -200]) if age >= 18 or r.random() < .2 else 0
    k = r.random()
    if k < .5:
        p["pip_dl_category"] = r.choice(["NONE","STANDARD","ENHANCED"]); p["pip_m_category"] = r.choice(["NONE","STANDARD","ENHANCED"])
    if .35 < k < .8:
        p["dla_sc_category"] = r.choice(["NONE","LOWER","MIDDLE","HIGHER"]); p["dla_m_category"] = r.choice(["NONE","LOWER","HIGHER"])
    if age >= 66:
        p["state_pension_reported"] = r.choice([5000, 9000])
        if r.random() < .1: p["aa_category"] = "LOWER"
    elif mode != "child":
        if r.random() < .4: p["employment_income"] = r.choice([5000, 12000, 30000]); p["hours_worked"] = r.choice([16, 30])*52
        if r.random() < .3: p["is_disabled_for_benefits"] = True
        if r.random() < .3: p["working_tax_credit_reported"] = 1; p["child_tax_credit_reported"] = 1
    if r.random() < .2 and mode != "child": p["care_hours"] = 40; p["carers_allowance_reported"] = 1; p["would_claim_carers_allowance"] = True
    return p
def home(r, year):
    fams = []
    for _ in range(r.choice([1,1,1,2])):
        ps = [person(r, year, "a")]
        if r.random() < .35: ps.append(person(r, year, "a"))
        if ps[0]["age"] < 66 and r.random() < .45: ps.append(person(r, year, "child"))
        c = lambda q=.7: r.random() < q
        fams.append({"people": ps, "facts": {"would_claim_uc": c(.6), "would_claim_pc": c(.8), "would_claim_housing_benefit": c(), "would_claim_council_tax_reduction": c(), "would_claim_IS": c(.3), "would_claim_tfc": c()}})
    rent = r.choice([0, 6000, 11000, 24000])
    return {"families": fams, "facts": {"region": r.choice(["LONDON","NORTH_EAST","SOUTH_EAST","WALES","SCOTLAND","SCOTLAND","NORTHERN_IRELAND"]), "rent": rent, "tenure_type": r.choice(["RENT_FROM_COUNCIL","RENT_PRIVATELY"]) if rent else "OWNED_OUTRIGHT", "council_tax": r.choice([900, 1800]), "savings": r.choice([0, 0, 5000])}}
def show(h):
    s = []
    for f in h["families"]:
        s.append("{" + "; ".join(",".join(f"{k.replace('_reported','').replace('_category','').replace('armed_forces_independence_payment','AFIP')}={v}" for k, v in p.items() if v not in (0, False, 'NONE')) for p in f["people"]) + "|" + ",".join(k.replace("would_claim_","") for k, v in f["facts"].items() if v) + "}")
    return " + ".join(s) + " @" + ",".join(f"{v}" for v in h["facts"].values())
@pytest.mark.parametrize("years", [[2015,2016,2017,2018],[2019,2020,2021],[2022,2023,2024],[2025,2026,2027,2028]])
def test_compare(years):
    blocks = {}
    for y in years:
        r = random.Random(83625 + y)
        blocks[str(y)] = {"year": y, "homes": [home(r, y) for _ in range(170)]}
    m, b = both({"blocks": blocks, "outputs": OUT}, str(years[0]))
    lines = [f"ZZ {years} missing main {m['missing']} branch {b['missing']}"]
    for key, block in blocks.items():
        M, B = m["out"][key], b["out"][key]
        n = len(block["homes"]); ch = []; kinds = collections.Counter(); none = []; ex = {}
        for i, h in enumerate(block["homes"]):
            d = {v: round(B[v][i] - M[v][i], 2) for v in B if v in M and abs(B[v][i] - M[v][i]) > .02}
            if not d: continue
            ch.append((i, d))
            dis = round(sum(d.get(v, 0) for v in DIS), 2)
            knock = {v: x for v, x in d.items() if v not in DIS and v != "household_net_income"}
            k = "+".join(v + ("^" if x > 0 else "v") for v, x in knock.items()) or "only disability"
            kinds[k] += 1
            if knock: ex.setdefault(k, (dis, knock, i))
            if not any(p.get("armed_forces_independence_payment", 0) > 0 for f in h["families"] for p in f["people"]): none.append(i)
        up = sum(d.get("household_net_income", 0) > .02 for i, d in ch); down = [d["household_net_income"] for i, d in ch if d.get("household_net_income", 0) < -.02]
        lines.append(f"ZZ {key}: homes {n} changed {len(ch)} gain {up} lose {len(down)} worst {min(down or [0])} noAFIP {len(none)}")
        if key in ("2015","2016","2017","2018","2025","2026"): kinds = collections.Counter({k: c for k, c in kinds.items() if "^" in k})
        for k, c in kinds.most_common(7):
            lines.append(f"ZZ   {c} {k}" + (f" dis{ex[k][0]} {ex[k][1]} {show(block['homes'][ex[k][2]])}" if k in ex else ""))
    pytest.fail("\n".join(l[:390] for l in lines))
AF = 10119.2
def one(region, facts, fam=None, extra=None, hh=None, year=2026):
    ps = [facts] + (extra or [])
    return {"families": [{"people": ps, "facts": fam or {}}], "facts": {"region": region, **(hh or {})}}
def test_fixed():
    P = dict(pip_dl_category="ENHANCED", pip_m_category="ENHANCED"); D = dict(dla_sc_category="HIGHER", dla_m_category="HIGHER")
    A = "armed_forces_independence_payment"; W = {"employment_income": 9000, "hours_worked": 16*52}
    rent = {"rent": 7000, "tenure_type": "RENT_FROM_COUNCIL", "council_tax": 1500}
    leg = {"would_claim_uc": False, "would_claim_uc_at_legacy_closure": False, "would_claim_housing_benefit": True, "would_claim_council_tax_reduction": True}
    H = {}
    for y in (2024, 2025, 2026):
        L = []
        for reg, la in [("SCOTLAND","GLASGOW_CITY"),("WALES","CARDIFF"),("LONDON","KINGSTON_UPON_THAMES"),("LONDON","MERTON"),("LONDON","WESTMINSTER"),("LONDON","NEWHAM"),("NORTHERN_IRELAND",None)]:
            for aw, name in ((P,"PIP"),(D,"DLA")):
                for flag in (False, True):
                    hh = dict(rent, **({"local_authority": la} if la else {}))
                    f = {"age": 45, A: AF, **aw, **W, "housing_benefit_reported": 1}
                    if flag: f["is_disabled_for_benefits"] = True
                    L.append((f"{la} {name}+AFIP work {'flag' if flag else 'noflag'}", one(reg, f, leg, hh=hh)))
        L.append(("Glasgow AFIP only", one("SCOTLAND", {"age":45, A: AF, **W, "housing_benefit_reported": 1}, leg, hh=dict(rent, local_authority="GLASGOW_CITY"))))
        L.append(("Glasgow ADP only", one("SCOTLAND", {"age":45, **P, **W, "housing_benefit_reported": 1}, leg, hh=dict(rent, local_authority="GLASGOW_CITY"))))
        L.append(("Glasgow AFIP+ADP no work ESA", one("SCOTLAND", {"age":45, A: AF, **P, "esa_income_reported": 5000, "housing_benefit_reported": 1}, leg, hh=dict(rent, local_authority="GLASGOW_CITY"))))
        L.append(("London AFIP+PIP UC private 30", one("LONDON", {"age":30, A: AF, **P}, {"would_claim_uc": True}, hh={"rent": 12000, "tenure_type": "RENT_PRIVATELY"})))
        L.append(("London pensioner AFIP+PIP PC", one("LONDON", {"age":70, A: AF, **P, "state_pension_reported": 9000}, {"would_claim_pc": True})))
        L.append(("London pensioner afip adjusted", one("LONDON", {"age":70, A: AF-3988.4, "pip_dl_category": "STANDARD", "afip_already_adjusted": True, "state_pension_reported": 9000}, {"would_claim_pc": True})))
        H[str(y)] = L
    blocks = {k: {"year": int(k), "homes": [h for _, h in L]} for k, L in H.items()}
    m, b = both({"blocks": blocks, "outputs": OUT + ["disability_premium","enhanced_disability_premium","severe_disability_premium","council_tax_reduction_applicable_amount","housing_benefit_applicable_amount"]}, "fixed")
    lines = [f"ZZF missing {m['missing']} {b['missing']}"]
    for k, L in H.items():
        for i, (n, _) in enumerate(L):
            M, B = m["out"][k], b["out"][k]
            d = {v: f"{M[v][i]:.0f}>{B[v][i]:.0f}" for v in B if v in M and abs(B[v][i]-M[v][i]) > .02}
            lines.append(f"ZZF {k} {n}: {d}")
    pytest.fail("\n".join(l[:390] for l in lines))
