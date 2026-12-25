"""Throwaway reader's table: made-up households only."""
import os, pickle, subprocess, sys, tempfile, warnings
from pathlib import Path
import numpy as np, pytest
from policyengine_uk import Simulation
warnings.filterwarnings("ignore")
BASE = "24bd242a38fceac09213265a77a2c0311e5fe635"
HB, CTR, PC, IS = "housing_benefit_applicable_income", "council_tax_reduction_applicable_income", "pension_credit_income", "income_support_applicable_income"
MER, GLA, CAR, BEL = ("LONDON", "MERTON"), ("SCOTLAND", "GLASGOW_CITY"), ("WALES", "CARDIFF"), ("NORTHERN_IRELAND", "BELFAST")
trust = lambda a: dict(miscellaneous_income=a, part_2_capital_income=a, part_2_capital_value=5000, part_2_capital_income_disregarded=a)
def annuity(p, a): return dict(private_pension_income=p + a, part_2_capital_income=a, part_2_capital_income_in_private_pension=a, part_2_capital_income_disregarded=a, part_2_capital_value=5000)
PRE = "income_tax_before_winter_fuel_payment_charge"
C = {}
for nm in (PRE, "legacy_means_test_deducted_income_tax"):
    for v in (0, 100): C[f"supplied {nm[:20]} {v},600"] = (MER, [[{"age": 72, "private_pension_income": 12570, **trust(2000), nm: v}, {"age": 72, "private_pension_income": 15570, nm: 600}]], dict(is_married=False))
C["two families, earned_taxable_income 0"] = (MER, [[dict(age=60, private_pension_income=12570, earned_taxable_income=2000, **trust(2000))], [dict(age=60, private_pension_income=14570, earned_taxable_income=0)]], {})
C["two families, plain"] = (MER, [[dict(age=60, private_pension_income=12570, **trust(2000))], [dict(age=60, private_pension_income=14570)]], {})
for loc in (MER, GLA, CAR, BEL):
    for e in (0, 5000):
        for a in (0, 1000): C[f"annuity {loc[0][:5]} earn {e} receipt {a}"] = (loc, [[dict(age=72, state_pension=11310, employment_income=e, **annuity(0, a))]], {})
        C[f"trust {loc[0][:5]} earn {e} receipt 1000"] = (loc, [[dict(age=72, state_pension=11310, employment_income=e, **trust(1000))]], {})
C["annuity LONDO higher rate, receipt 0"] = (MER, [[dict(age=72, state_pension=11310, employment_income=30000, **annuity(9000, 0))]], {})
C["annuity LONDO higher rate, receipt 1000"] = (MER, [[dict(age=72, state_pension=11310, employment_income=30000, **annuity(9000, 1000))]], {})
C["IS supplement 0"] = (GLA, [[dict(age=60, private_pension_income=12570)]], {})
C["IS supplement 500"] = (GLA, [[dict(age=60, private_pension_income=12570, scottish_carer_supplement=500)]], {})
C["PC award small earnings, annuity 0"] = (MER, [[dict(age=72, state_pension=9000, employment_income=5000, **annuity(0, 0))]], dict(would_claim_pc=True))
C["PC award small earnings, annuity 3000"] = (MER, [[dict(age=72, state_pension=9000, employment_income=5000, **annuity(0, 3000))]], dict(would_claim_pc=True))
C["self employed MA, trust 0"] = (MER, [[dict(age=68, state_pension=11310), dict(age=68, self_employment_income=15000, state_pension=9000)]], {})
C["self employed MA, trust 9000"] = (MER, [[dict(age=68, state_pension=11310, **trust(9000)), dict(age=68, self_employment_income=15000, state_pension=9000)]], {})

def work(run):
    out = {}
    for name, (loc, fams, unit) in C.items():
        Y = lambda d: {k: {2026: v} for k, v in d.items()}; s = dict(people={}, benunits={}, households={}); mem = []
        for f, fam in enumerate(fams):
            ids = []
            for j, p in enumerate(fam): ids.append(f"p{f}_{j}"); s["people"][ids[-1]] = Y(p)
            s["benunits"][f"b{f}"] = dict(members=ids, **Y({**dict(would_claim_uc=False, would_claim_pc=False, would_claim_housing_benefit=True, would_claim_council_tax_reduction=True), **unit})); mem += ids
        s["households"]["h"] = dict(members=mem, **Y(dict(region=loc[0], local_authority=loc[1], tenure_type="RENT_FROM_COUNCIL", council_tax=2000, rent=9000)))
        sim = Simulation(situation=s); out[name] = {v: [round(float(x), 2) for x in sim.calculate(v, 2026)] for v in (HB, CTR, PC, IS, "housing_benefit", "pension_credit", "simulated_council_tax_reduction_benunit")}
    return out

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
    for n in new: out.append(f"{n}: " + " | ".join(f"{k} {old[n][k]}->{new[n][k]}" if old[n][k] != new[n][k] else f"{k} = {new[n][k]}" for k in new[n]).replace("_applicable_income", "").replace("council_tax_reduction", "ctr").replace("housing_benefit", "HB").replace("pension_credit", "PC").replace("simulated_ctr_benunit", "CTRaward").replace("income_support", "IS"))
    pytest.fail("\n".join(out), pytrace=False)
