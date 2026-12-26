import json, os, subprocess, sys, tempfile
MAIN = "3e1d734e204a40e327b9eda004c1a53c8058f0fa"
OUT = ["pension_credit_income", "guarantee_credit", "savings_credit", "housing_benefit", "housing_benefit_applicable_income", "simulated_council_tax_reduction_benunit", "winter_fuel_payment", "cost_of_living_means_tested_payment", "pension_age_winter_heating_payment", "household_net_income"]
def one(y, fams, **h):
    from policyengine_uk import Simulation
    pe, bu = {}, {}
    for j, m in enumerate(fams):
        ns = [f"p{j}_{k}" for k in range(len(m))]
        for n, p in zip(ns, m): pe[n] = {k: {y: v} for k, v in p.items()}
        bu[f"b{j}"] = dict(members=ns, would_claim_uc={y: False}, would_claim_pc={y: True}, claims_all_entitled_benefits={y: True})
    hh = {"h": dict(members=list(pe), **{k: {y: v} for k, v in h.items()})}
    s = Simulation(situation=dict(people=pe, benunits=bu, households=hh))
    return {o: round(float(s.calculate(o, y, map_to="household")[0]), 4) for o in OUT}
def homes():
    r = {}
    for c in (0, 907.4):
        r[f"trader 70 profit 14000 NI entered 0, C3 {c}"] = one(2025, [[dict(age=70, self_employment_income=14000, national_insurance=0, ni_class_3=c)]], region="NORTH_WEST", savings=0)
        w = dict(region="WALES", savings=20000, rent=7800, council_tax=2000, tenure_type="RENT_FROM_COUNCIL")
        r[f"couple 75/62 2023, C3 {c}"] = one(2023, [[dict(age=75, state_pension=2029.81, pension_credit_reported=1, ni_class_3=c), dict(age=62, self_employment_income=14000.69, pension_credit_self_employment_deductions=594.3)]], **w)
        r[f"couple 80/62 2024, C3 {c}"] = one(2024, [[dict(age=80, state_pension=3680, pension_credit_reported=1, ni_class_3=c), dict(age=62, self_employment_income=14000.19, private_pension_income=3000)]], **dict(w, savings=0))
    for y, sp in ((2018, 8600), (2022, 9500), (2023, 10500), (2024, 11500), (2026, 12600)):
        for reg in ("NORTH_WEST", "NORTHERN_IRELAND", "SCOTLAND"):
            r[f"two families of pensioners {y} {reg} SP {sp}"] = one(y, [[dict(age=70, state_pension=sp, ni_class_3=907.4)], [dict(age=70, state_pension=20000)]], region=reg, savings=0)
    return r
if __name__ == "__main__" and len(sys.argv) == 2:
    json.dump(homes(), open(sys.argv[1], "w")); sys.exit()
def test_all():
    import pytest
    t = tempfile.mkdtemp(); root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    subprocess.run(["git", "-C", root, "fetch", "--quiet", "--depth", "1", "origin", MAIN], check=True)
    subprocess.run(["git", "-C", root, "worktree", "add", "--quiet", "--detach", t + "/main", MAIN], check=True)
    open(t + "/w.py", "w").write(open(os.path.abspath(__file__)).read()); R = []
    for i, tree in enumerate((t + "/main", root)):
        p = subprocess.run([sys.executable, t + "/w.py", f"{t}/{i}.json"], cwd=tree, env=dict(os.environ, PYTHONPATH=tree), capture_output=True, text=True)
        if p.returncode: pytest.fail(p.stderr[-2500:], pytrace=False)
        R.append(json.load(open(f"{t}/{i}.json")))
    L = []
    for k in R[0]:
        L.append(k + ": " + " ".join(f"{o.replace('cost_of_living_means_tested_payment','COL').replace('winter_fuel_payment','WFP').replace('housing_benefit','HB').replace('pension_credit','PC')}={a}>{R[1][k][o]}" for o, a in R[0][k].items() if a or R[1][k][o]))
    pytest.fail("TABLE\n" + "\n".join(L), pytrace=False)
