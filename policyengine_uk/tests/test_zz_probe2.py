"""Throwaway: the homes that the texts name, main beside the change."""
import fcntl, json, os, subprocess, sys
import numpy as np
MAIN = "79a448f351230d814cdda590aab320f93b6bdfc5"
W, G, SP, PP, SE = "employment_income", "gift_aid", "state_pension", "private_pension_income", "self_employment_income"
OWN = dict(tenure_type="OWNED_OUTRIGHT", council_tax=1400)
council = lambda rent, ct=1400: dict(tenure_type="RENT_FROM_COUNCIL", rent=rent, council_tax=ct)
HB = dict(would_claim_housing_benefit=True); UC = dict(would_claim_uc=True)
CASES = {}
def add(name, people, gift, **k):
    CASES[name] = (people, k)
    CASES[name + " no gift"] = ([{a: b for a, b in p.items() if a not in (G, "gift_aid_grossed_up")} for p in people], k)
for w in (12570, 13570, 30000): add(f"wages {w}", [{"age": 40, W: w, G: 1000}], 1)
add("SP 11000", [{"age": 72, SP: 11000, G: 1000}], 1, home=OWN)
add("SP 11000 wages 300", [{"age": 72, SP: 11000, W: 300, G: 1000}], 1, home=OWN)
add("trader", [{"age": 40, SE: 12570, G: 1000}, {"age": 1}], 1, bu=UC)
for child_of in (0,): add("uc falls", [{"age": 45, PP: 12570, G: 1000}, {"age": 45, W: 20000}, {"age": 5}], 1, bu={**UC, "is_married": True}, home=dict(rent=9000, tenure_type="RENT_PRIVATELY"))
add("uc falls 2", [{"age": 45, PP: 12570}, {"age": 45, W: 20000, G: 1000}, {"age": 5}], 1, bu={**UC, "is_married": True}, home=dict(rent=9000, tenure_type="RENT_PRIVATELY"))
add("saver", [{"age": 50, W: 10000, "personal_pension_contributions": 2000, G: 1000}], 1, home=OWN, bu=UC)
add("couple", [{"age": 75, SP: 10004.35, PP: 6150.49, G: 2417.71}, {"age": 72, SP: 3892.94, PP: 2598.42}], 1, home=council(4719.98), bu={**HB, "is_married": True})
for r in ("WALES", "SCOTLAND", "LONDON"):
    add(f"working age {r}", [{"age": 60, PP: 12570, G: 1000}], 1, home=council(6000), region=r)
    add(f"working age big {r}", [{"age": 60, PP: 12570, G: 10056}], 1, home=council(6000), region=r)
add("wales trade", [{"age": 60, PP: 13000, SE: 2000, G: 1500}, {"age": 58}], 1, home=council(6000), region="WALES", bu={"is_married": True})
add("cost of living", [{"age": 72, SP: 13000, G: 7200}], 1, year=2022, region="WALES", home=council(6000, 1500), bu=HB)
add("eis", [{"age": 45, W: 20000, G: 1000, "other_tax_credits": 1200}, {"age": 45}], 1, bu={"is_married": True})
add("negative", [{"age": 45, W: 55000, G: -1000}], 1)
add("scot SP 1000", [{"age": 72, SP: 1000, G: 800}], 1, region="SCOTLAND")
add("tiny cgt", [{"age": 45, "capital_gains": 13000, G: 7200}], 1, year=2024)
SHOW = ["income_tax", "gift_aid_charge", "pension_credit", "universal_credit", "housing_benefit", "council_tax_benefit", "cost_of_living_means_tested_payment", "household_net_income"]
def one(people, year=2026, region="LONDON", bu=None, home=None):
    from policyengine_uk import Simulation
    n = [f"p{i}" for i in range(len(people))]; y = lambda d: {k: {year: v} for k, v in d.items()}
    sim = Simulation(situation=dict(people={a: y(p) for a, p in zip(n, people)}, benunits={"b": {"members": n, **y(bu or {})}}, households={"h": {"members": n, **y(dict(region=region) | (home or {}))}}))
    return " ".join(f"{v[:14]}={np.asarray(sim.calculate(v, year), float).round(2).tolist()}" for v in SHOW if v in sim.tax_benefit_system.variables and np.asarray(sim.calculate(v, year)).any())
def everything(): return {k: one(p, **a) for k, (p, a) in CASES.items()}
if __name__ == "__main__":
    json.dump(everything(), open(sys.argv[1], "w"))
else:
    import pytest
    def test_probe():
        with open("/tmp/lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if not os.path.isdir("/tmp/main"):
                subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", MAIN], check=True)
                subprocess.run(["git", "worktree", "add", "-q", "--detach", "/tmp/main", MAIN], check=True)
        subprocess.run([sys.executable, __file__, "/tmp/probe.json"], cwd="/tmp/main", env={**os.environ, "PYTHONPATH": "/tmp/main"}, check=True)
        m, c = json.load(open("/tmp/probe.json")), everything()
        pytest.fail("PROBE" + "".join(f"@@{k}@M {m[k]}@C {c[k]}" for k in CASES), pytrace=False)
