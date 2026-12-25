"""Throwaway reader's table: made-up households only."""
import os, pickle, subprocess, sys, tempfile, warnings
from pathlib import Path
import numpy as np, pytest
from policyengine_uk import Simulation
warnings.filterwarnings("ignore")
BASE = "24bd242a38fceac09213265a77a2c0311e5fe635"
D = "housing_benefit_non_dep_deductions"

def home(rents, age=75, lodging=0, res="EVERY_JOINT_OCCUPIER", when="2026", nd_age=30, year=2026, region="SOUTH_EAST"):
    s = dict(people={}, benunits={}, households={}); Y = lambda d: {k: {year: v} for k, v in d.items()}
    for i, r in enumerate(rents):
        p = dict(age=age, is_household_head=i == 0, is_liable_for_household_rent=True)
        if i == 1 and lodging: p.update(rent_paid_as_lodger=lodging)
        s["people"][f"t{i}"] = Y(p); b = Y(dict(would_claim_uc=False, would_claim_pc=False, would_claim_housing_benefit=True))
        if r is not None: b["benunit_rent"] = {when: r + (lodging if i == 1 else 0)}
        s["benunits"][f"b{i}"] = dict(members=[f"t{i}"], **b)
    s["people"]["sam"] = Y(dict(age=nd_age, is_liable_for_household_rent=False)); s["benunits"]["sam"] = dict(members=["sam"], **Y(dict(non_dependant_normally_resides_with=res)))
    s["households"]["h"] = dict(members=list(s["people"]), **Y(dict(rent=12000, tenure_type="RENT_FROM_COUNCIL", region=region)))
    return Simulation(situation=s)

def show(sim, year=2026): return " ".join(f"{n}={[round(float(x), 2) for x in sim.calculate(v, year)]}" for n, v in (("ded", D), ("elig", "housing_benefit_eligible_rent"), ("HB", "housing_benefit")))

def attempt(f):
    try: return f()
    except Exception as e: return f"{type(e).__name__}: {str(e)[:260]}"

def swapped(new):
    sim = home([None, 12000]); sim.set_input("benunit_rent", 2026, np.array(new + [0], dtype=float)); return show(sim)

CASES = {
    "A pays 12000, B lodges 2000 with A, Sam with B only": lambda: show(home([12000, 0], lodging=2000, res="OTHER_JOINT_OCCUPIERS")),
    "A pays 12000, B lodges 2000 with A, Sam with both": lambda: show(home([12000, 0], lodging=2000)),
    "head pays 0, Sam with head only": lambda: show(home([0, 12000], res="HOUSEHOLD_HEAD_FAMILY")),
    "3000/9000": lambda: show(home([3000, 9000])),
    "3000/9000 Belfast": lambda: show(home([3000, 9000], region="NORTHERN_IRELAND")),
    "3000/9000 Sam with B only": lambda: show(home([3000, 9000], res="OTHER_JOINT_OCCUPIERS")),
    "set_input 3000/9000 after None/12000": lambda: swapped([3000, 9000]),
    "set_input 0/12000 after None/12000": lambda: swapped([0, 12000]),
    "month:2026-01:12 for both": lambda: show(home([3000, 9000], when="month:2026-01:12")),
    "month 2026-01 for both": lambda: show(home([250, 750], when="2026-01")),
}

def work(run): return {k: attempt(f) for k, f in CASES.items()}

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


def test_cases():
    new, old = work(0), on_base(0, other_tree()); out = []
    for k in new: out += [f"{k}: base {old[k]}", f"      head {new[k]}"]
    pytest.fail("\n".join(out), pytrace=False)
