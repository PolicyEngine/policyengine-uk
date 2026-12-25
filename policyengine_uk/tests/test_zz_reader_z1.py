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
OUT = ["armed_forces_independence_payment","pip","dla","attendance_allowance","adult_disability_payment","child_disability_payment","pension_credit","housing_benefit","universal_credit","council_tax_benefit","carers_allowance","carer_support_payment","income_support","esa_income","jsa_income","child_tax_credit","working_tax_credit","tax_free_childcare","extended_childcare_entitlement","cost_of_living_support_payment","benefit_cap_reduction","income_tax","household_net_income"]
def test_cash():
    A = "armed_forces_independence_payment"; L = []
    leg = {"would_claim_uc": False, "would_claim_uc_at_legacy_closure": False, "would_claim_housing_benefit": True, "would_claim_council_tax_reduction": True}
    for age in (45,):
        for pay in (12000, 15000, 18000):
            for inc in ({A: 10119.2, "pip_dl_category": "ENHANCED", "pip_m_category": "ENHANCED"}, {A: 10119.2}, {"pip_dl_category": "ENHANCED", "pip_m_category": "ENHANCED"}):
                h = {"families": [{"people": [{"age": age, "employment_income": pay, "hours_worked": 30*52, "housing_benefit_reported": 1, **inc}], "facts": leg}], "facts": {"region": "SCOTLAND", "local_authority": "GLASGOW_CITY", "rent": 9000, "tenure_type": "RENT_FROM_COUNCIL", "council_tax": 1500}}
                L.append((f"{pay} {'+'.join(k[:6] for k in inc)}", h))
    blocks = {str(y): {"year": y, "homes": [h for _, h in L]} for y in (2025, 2026)}
    m, b = both({"blocks": blocks, "outputs": OUT + ["disability_premium"]}, "cash")
    lines = []
    for k in blocks:
        for i, (n, _) in enumerate(L):
            M, B = m["out"][k], b["out"][k]
            lines.append(f"ZZG {k} {n}: " + str({v: f"{M[v][i]:.2f}>{B[v][i]:.2f}" for v in ("disability_premium","housing_benefit","council_tax_benefit","household_net_income")}))
    pytest.fail("\n".join(lines))
