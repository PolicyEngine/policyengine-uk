"""Throwaway reader test: made-up households only."""
import base64, zlib, hashlib, random
import numpy as np, pytest
from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
REG = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"]
PAYS = [0, 1, 4999, 5000, 5001, 8112, 9100, 12570, 24999, 25000, 25001, 50269, 50270, 50271, 60000, 150000]
C1 = "gov.hmrc.national_insurance.class_1"
V, S = "claims_veteran_employer_ni_relief", "claims_special_tax_site_employer_ni_relief"
OUT = ["ni_class_1_employer", "ni_class_1_employee", "employment_income", "employer_cost", "adjusted_employer_cost",
       "baseline_employer_cost", "salary_sacrifice_pension_ni_employer", "income_tax", "national_insurance"]
HOUT = ["household_net_income", "gov_balance"]
REFORMS = {"none": lambda y: None,
           "rate": lambda y: {f"{C1}.employer_scale[1].rate": {f"{y}-01-01.2100-12-31": 0.2}},
           "thr": lambda y: {f"{C1}.employer_scale[1].threshold": {f"{y}-01-01.2100-12-31": 300.0}, f"{C1}.thresholds.upper_secondary_threshold": {f"{y}-01-01.2100-12-31": 500.0}},
           "pen": lambda y: {"gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions": {f"{y}-01-01.2100-12-31": False}}}

def make(year, n, claims, seed=0):
    r = random.Random(seed * 1000 + year)
    s = {"people": {}, "benunits": {}, "households": {}}; info = []
    for h in range(n):
        fams = 2 if h % 7 == 0 else 1
        mem = []
        for f in range(fams):
            fam = []
            for a in range(r.choice([1, 2])):
                p = f"p{h}_{f}_{a}"
                pay = r.choice(PAYS + [r.randrange(1, 90000)] * 6)
                q = dict(age=r.choice([15, 16, 18, 20, 21, 23, 24, 25, 35, 50, 66, 70]), is_apprentice=r.random() < .3, employment_income=pay,
                         self_employment_income=r.choice([0, 0, 0, -3000, 9000]), employer_pension_contributions=r.choice([0, 0, 2000]),
                         statutory_sick_pay=r.choice([0, 0, 0, 1500]),
                         pension_contributions_via_salary_sacrifice=r.choice([0, 0, 0, 6000]) if pay > 20000 else 0)
                c = r.choice(["", "", "V", "S", "VS"])
                if claims:
                    if "V" in c: q[V] = True
                    if "S" in c: q[S] = True
                    if h % 5 == 0 and c == "": q[V] = False; q[S] = False
                s["people"][p] = {k: {year: v} for k, v in q.items()}
                fam.append(p); info.append((h, c if claims else "", q))
            if r.random() < .4:
                p = f"c{h}_{f}"; s["people"][p] = {"age": {year: r.choice([0, 3, 9, 14])}}; fam.append(p); info.append((h, "", {"age": 5}))
            s["benunits"][f"b{h}_{f}"] = {"members": fam}; mem += fam
        s["households"][f"h{h}"] = {"members": mem, "region": {year: REG[h % 5]}}
    return s, info

def hashes(sim, year, n):
    vals = [np.asarray(sim.calculate(v, year), float) for v in OUT]
    hh = [np.asarray(sim.calculate(v, year), float) for v in HOUT]
    hid = np.asarray(sim.populations["household"].members_entity_id)
    out = b""
    for h in range(n):
        d = [np.round(v[hid == h], 3).tolist() for v in vals] + [float(round(v[h], 2)) for v in hh]
        out += hashlib.sha1(repr(d).encode()).digest()[:2]
    return out

def test_noclaim_hash():
    out = {}
    N = 120
    for y in range(2023, 2030):
        for name, f in REFORMS.items():
            if name != "none" and y not in (2023, 2025, 2026, 2029): continue
            s, _ = make(y, N, False)
            out[f"{y}{name}"] = hashes(Simulation(situation=s, reform=f(y)), y, N)
    lines = [f"@{k} {hashlib.sha1(v).hexdigest()[:12]}" for k, v in out.items()]
    pytest.fail("HASHES\n" + "\n".join(" ".join(lines[i:i+10]) for i in range(0,len(lines),10)), pytrace=False)

