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
    d = Path(f"/tmp/zz_driver.py"); d.write_text((HERE / "zz_driver.txt").read_text())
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
RATE = {2015: 85.80, 2016: 85.80, 2017: 86.65, 2018: 89.25, 2019: 91.40, 2020: 92.95, 2021: 93.40, 2022: 96.30, 2023: 106.00, 2024: 113.10, 2025: 115.00, 2026: 119.35, 2027: None, 2028: None}
OUT = ["sda","pension_credit","housing_benefit","universal_credit","council_tax_benefit","winter_fuel_allowance","pawhp","carers_allowance","carer_support_payment","scottish_carer_supplement","income_support","esa_income","jsa_income","child_tax_credit","working_tax_credit","tax_free_childcare","extended_childcare_entitlement","targeted_childcare_entitlement","income_tax","household_net_income","gov_balance","gov_spending"]
OV = ["incapacity_benefit_reported","maternity_allowance_reported","esa_contrib_reported","jsa_contrib_reported","widowed_parents_allowance_reported","war_widows_pension_reported"]
def person(r, year, sda_p):
    old = r.random() < .6
    p = {"age": r.choice([66,67,70,75,80,85,90]) if old else r.choice([30,45,50,55,60,63])}
    has = r.random() < sda_p
    if has: p["sda_reported"] = r.choice([1, 500, 4500, 6000])
    if old and r.random() < .85: p["state_pension_reported"] = r.choice([52*40, 52*70, 52*95, 9000, 12000, round(r.uniform(500, 13000),2)])
    for v in OV:
        if r.random() < (.12 if has else .04):
            if old and v.split("_")[0] in ("incapacity","maternity","esa","jsa","widowed"): continue
            p[v] = r.choice([-500, 0, 520, 52*50, 52*80, 52*110, 52*188.15, round(r.uniform(100,9000),2)])
    if r.random() < .15: p["iidb_reported"] = r.choice([1000, 5000])
    if r.random() < .15: p["afcs_reported"] = r.choice([1000, 5000])
    if old and r.random() < .4: p["private_pension_income"] = r.choice([1500, 5000, 12000])
    if r.random() < .2: p["employment_income"] = r.choice([3000, 9000, 25000]); p["hours_worked"] = r.choice([8,16,35])*52
    if r.random() < .15: p["care_hours"] = 40; p["carers_allowance_reported"] = 1; p["would_claim_carers_allowance"] = True
    return p, has
def home(r, year):
    fams = []
    for _ in range(r.choice([1,1,1,2])):
        ps = [person(r, year, .6)[0]]
        if r.random() < .4: ps.append(person(r, year, .3)[0])
        if ps[0]["age"] < 56 and r.random() < .5: ps.append({"age": r.choice([1,3,6,10]), "childcare_expenses": r.choice([0, 3000])})
        c = lambda q=.7: r.random() < q
        fams.append({"people": ps, "facts": {"would_claim_uc": c(.5), "would_claim_pc": c(.8), "would_claim_housing_benefit": c(), "would_claim_council_tax_reduction": c(), "would_claim_tfc": c()}})
    rent = r.choice([0, 0, 5000, 9000])
    return {"families": fams, "facts": {"region": r.choice(["LONDON","NORTH_EAST","SOUTH_EAST","WALES","SCOTLAND","NORTHERN_IRELAND"]), "rent": rent, "tenure_type": "RENT_FROM_COUNCIL" if rent else "OWNED_OUTRIGHT", "council_tax": r.choice([900, 1800]), "savings": r.choice([0, 0, 5000, 12000])}}
def show(h):
    s = []
    for f in h["families"]:
        s.append("{" + "; ".join(",".join(f"{k.replace('_reported','')}={v}" for k, v in p.items() if v not in (0, False)) for p in f["people"]) + "|" + ",".join(k.replace("would_claim_","") for k, v in f["facts"].items() if v) + "}")
    return " + ".join(s) + " @" + ",".join(f"{v}" for v in h["facts"].values())
@pytest.mark.parametrize("years", [[2015,2016,2017],[2018,2019,2020,2021],[2022,2023,2024],[2025,2026,2027,2028]])
def test_compare(years):
    blocks = {}
    for y in years:
        r = random.Random(93430 + y)
        blocks[str(y)] = {"year": y, "homes": [home(r, y) for _ in range(170)]}
    blocks[f"{years[-1]}R"] = {"year": years[-1], "homes": blocks[str(years[-1])]["homes"][:60], "reform": {"gov.dwp.sda.maximum": {str(years[-1]): 200}}}
    m, b = both({"blocks": blocks, "outputs": OUT}, str(years[0]))
    lines = [f"ZZ {years} missing main {m['missing']} branch {b['missing']}"]
    for key, block in blocks.items():
        M, B = m["out"][key], b["out"][key]
        n = len(block["homes"]); ch = []; kinds = collections.Counter(); lawbad = []; unexpected = []
        for i, h in enumerate(block["homes"]):
            d = {v: round(B[v][i] - M[v][i], 2) for v in B if v in M and abs(B[v][i] - M[v][i]) > .02}
            if d: ch.append((i, d)); kinds["+".join(v + ("^" if d[v] > 0 else "v") for v in d if v not in ("household_net_income","gov_balance","gov_spending"))] += 1
            if d and not any("sda_reported" in p for f in h["families"] for p in f["people"]): unexpected.append(i)
        up = [(i, d) for i, d in ch if d.get("household_net_income", 0) > .02]
        down = [d["household_net_income"] for i, d in ch if d.get("household_net_income", 0) < -.02]
        lines.append(f"ZZ {key}: homes {n} changed {len(ch)} gain {len(up)} lose {len(down)} worst {min(down or [0])} noSDAchanged {unexpected}")
        lines.append("ZZ   " + "; ".join(f"{c} {k}" for k, c in kinds.most_common(12)))
        up.sort(key=lambda t: -t[1]["household_net_income"])
        for i, d in up[:2]: lines.append(f"ZZ  UP {d} {show(block['homes'][i])}")
    pytest.fail("\n".join(l[:390] for l in lines))
