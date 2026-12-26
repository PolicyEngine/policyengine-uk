import json, os, random, subprocess, sys
from pathlib import Path
import pytest

MAIN = "3099b82e2318560c8c168aa53ed5e04f21f2e03b"
WORKER = r'''
import json, sys, numpy as np
from policyengine_uk import Simulation
from policyengine_uk.utils.scenario import Scenario
out = []
for job in json.load(open(sys.argv[1])):
    y = job["year"]
    people, bens, hhs = {}, {}, {}
    for h, home in enumerate(job["homes"]):
        names = []
        for u, unit in enumerate(home["units"]):
            mem = []
            for i, p in enumerate(unit):
                n = f"h{h}u{u}p{i}"
                people[n] = {k: ({int(a): b for a, b in v.items()} if isinstance(v, dict) else {y: v}) for k, v in p.items()}
                mem.append(n)
            bens[f"h{h}u{u}"] = {"members": mem}
            for k, v in (home.get("ben") or {}).get(str(u), {}).items():
                bens[f"h{h}u{u}"][k] = {y: v}
            names += mem
        d = {"members": names, "region": {y: home.get("region", "NORTH_WEST")}}
        if home.get("tenure"):
            d["tenure_type"] = {y: home["tenure"]}
        hhs[f"h{h}"] = d
    kw = {}
    if job.get("reform"):
        kw["scenario"] = Scenario(parameter_changes=job["reform"])
    sim = Simulation(situation=dict(people=people, benunits=bens, households=hhs), **kw)
    r = {}
    for v in ["maintenance_loan", "maintenance_loan_household_income", "is_claimant_or_partner"] + job.get("also", []):
        r[v] = [float(x) for x in sim.calculate(v, y)]
    r["place"] = [str(x) for x in sim.calculate("maintenance_loan_living_arrangement", y).decode_to_str()]
    out.append(r)
json.dump(out, open(sys.argv[2], "w"))
'''


def both(tmp, jobs):
    (tmp / "w.py").write_text(WORKER)
    (tmp / "in.json").write_text(json.dumps(jobs))
    main = tmp / "main"
    main.mkdir()
    for c in (["init", "-q"], ["fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", MAIN], ["checkout", "-q", "FETCH_HEAD"]):
        subprocess.run(["git", *c], cwd=main, check=True)
    ps = {}
    for name, root in (("main", main), ("here", Path.cwd())):
        ps[name] = subprocess.Popen([sys.executable, str(tmp / "w.py"), str(tmp / "in.json"), str(tmp / f"{name}.json")], cwd=root,
            env={**os.environ, "PYTHONPATH": str(root)}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for name, p in ps.items():
        o = p.communicate()[0]
        if p.returncode:
            pytest.fail(name + " worker: " + o[-2500:])
    return json.loads((tmp / "main.json").read_text()), json.loads((tmp / "here.json").read_text())


# regs 80A, 80B, 105: at home, London, elsewhere: maximum, step, reg 80B maximum, first step, smallest
LAW = {
    2016: ((6904, 10702, 8200), (8.59, 8.34, 8.49), (8144, 11671, 9347), (5.384, 5.743, 5.496), (3039, 5330, 3821)),
    2017: ((7097, 11002, 8430), (8.36, 8.12, 8.26), (8372, 11998, 9609), (5.237, 5.59, 5.346), (3124, 5479, 3928)),
    2018: ((7324, 11354, 8700), (8.1, 7.87, 8.01), (8640, 12382, 9916), (5.075, 5.418, 5.185), (3224, 5654, 4054)),
    2019: ((7529, 11672, 8944), (7.88, 7.66, 7.79), (8882, 12729, 10194), (4.936, 5.272, 5.043), (3314, 5812, 4168)),
    2020: ((7747, 12010, 9203), (7.66, 7.46, 7.58), (9140, 13098, 10490), (4.797, 5.13, 4.903), (3410, 5981, 4289)),
    2021: ((7987, 12382, 9488), (7.43, 7.24, 7.36), (9423, 13504, 10815), (4.653, 4.979, 4.76), (3516, 6166, 4422)),
    2022: ((8171, 12667, 9706), (7.27, 7.08, 7.2), (9640, 13815, 11064), (4.551, 4.867, 4.654), (3597, 6308, 4524)),
    2023: ((8400, 13022, 9978), (7.08, 6.89, 7.01), (9910, 14202, 11374), (4.431, 4.736, 4.531), (3698, 6485, 4651)),
    2024: ((8610, 13348, 10227), (6.91, 6.73, 6.84), (10158, 14557, 11658), (4.323, 4.624, 4.42), (3790, 6647, 4767)),
    2025: ((8877, 13762, 10544), (6.71, 6.53, 6.64), (10473, 15008, 12019), (4.196, 4.487, 4.289), (3907, 6853, 4915)),
    2026: ((9118, 14135, 10830), (6.54, 6.36, 6.47), (10757, 15415, 12345), (4.088, 4.37, 4.179), (4013, 7039, 5048)),
}


def steps(x, floor, step):
    return max(0, round(100 * (x - floor))) * 10 // round(1000 * step)


def loan(year, income, place, special=False):
    mx, st, smx, s1, mn = (a[place] for a in LAW[min(max(year, 2016), 2026)])
    if special:
        a = smx - steps(min(income, 42875), 25000, s1) - steps(income, 42875, st)
    else:
        a = mx - steps(income, 25000, st)
    return max(mn, a)


def P(age, pay=0, **k):
    return dict(age=age, employment_income=pay, **k)


def S(age, pay=0, home=False, **k):
    return P(age, pay, in_HE=True, **({"maintenance_loan_living_arrangement": "LIVING_WITH_PARENTS"} if home else {}), **k)


R = "RENT_PRIVATELY"
pp = [P(48, 30_000), P(46, 20_000)]
# label, home, index of the student, law income, place by law (0 home, 2 away), special
H = [
    ("issue: both parents 50k, one family", dict(units=[pp + [S(19)]]), 2, 50_000, 0, 0),
    ("A sister of 17 with 8,000 pay in the family", dict(units=[pp + [S(19), P(17, 8_000)]]), 2, 50_000 - 1130, 0, 0),
    ("A brother of 18 with 8,000 pay in the family", dict(units=[pp + [S(19), P(18, 8_000)]]), 2, 50_000, 0, 0),
    ("A brother of 18 with 4,000 pay in the family", dict(units=[pp + [S(19), P(18, 4_000)]]), 2, 50_000, 0, 0),
    ("B student of 26 in both parents' family", dict(units=[pp + [S(26)]]), 2, 0, 0, 0),
    ("B student of 25, parents 30k", dict(units=[[P(50, 30_000), P(50), S(25)]]), 2, 0, 0, 0),
    ("B student of 26, one parent 50k, rented", dict(units=[[P(50, 50_000), S(26)]], tenure=R), 1, 0, 0, 0),
    ("B student of 26, one parent 50k, owned", dict(units=[[P(50, 50_000), S(26)]]), 1, 0, 0, 0),
    ("B student of 20 with baby in both parents' family", dict(units=[[P(48, 30_000, is_parent=True), P(46, 20_000, is_parent=True), S(20, is_parent=True), P(1)]]), 2, 0, 0, 1),
    ("lone parent 50k, student 19, owned", dict(units=[[P(48, 50_000), S(19)]]), 1, 50_000, 0, 0),
    ("lone parent 50k, student 19, rented", dict(units=[[P(48, 50_000), S(19)]], tenure=R), 1, 50_000, 0, 0),
    ("G 5 more children", dict(units=[pp + [S(19)] + [P(a) for a in (15, 12, 9, 6, 3)]]), 2, 50_000 - 5 * 1130, 0, 0),
    ("G 4 more children", dict(units=[pp + [S(19)] + [P(a) for a in (15, 12, 9, 6)]]), 2, 50_000 - 4 * 1130, 0, 0),
    ("G 1 more child", dict(units=[pp + [S(19), P(12)]]), 2, 50_000 - 1130, 0, 0),
    ("F parents pay 8,000 into a pension", dict(units=[[P(48, 30_000, personal_pension_contributions=8_000), P(46, 20_000), S(19)]]), 2, 42_000, 0, 0),
    ("F parents pay 4,000 by payroll pension", dict(units=[[P(48, 30_000, employee_pension_contributions=4_000), P(46, 20_000), S(19)]]), 2, 46_000, 0, 0),
    ("C entered, rented, parent 26k, sister 10", dict(units=[[P(48, 26_000), P(10)], [S(20, home=True)]], tenure=R), 2, 26_000 - 1130, 0, 0),
    ("C entered, rented, parent 27k, sisters 10+8", dict(units=[[P(48, 27_000), P(10), P(8)], [S(20, home=True)]], tenure=R), 3, 27_000 - 2260, 0, 0),
    ("C entered, owned, parent of 58 27k, sisters 14+12", dict(units=[[P(58, 27_000), P(14), P(12)], [S(20, home=True)]]), 3, 27_000 - 2260, 0, 0),
    ("C entered, rented, parent 35k, sister 10", dict(units=[[P(48, 35_000), P(10)], [S(20, home=True)]], tenure=R), 2, 35_000 - 1130, 0, 0),
    ("F entered, rented, parent 28k, pension 2,500", dict(units=[[P(48, 28_000, employee_pension_contributions=2_500)], [S(20, home=True)]], tenure=R), 1, 25_500, 0, 0),
    ("A entered, rented, parent 25k, sister 17 pay 3,000", dict(units=[[P(48, 25_000), P(17, 3_000)], [S(20, home=True)]], tenure=R), 2, 23_870, 0, 0),
    ("entered, rented, parent 45k", dict(units=[[P(48, 45_000)], [S(20, home=True)]], tenure=R), 1, 45_000, 0, 0),
    ("D entered: grandparents 72/70 50k, mother 45 20k", dict(units=[[P(72, 0, private_pension_income=30_000), P(70, 0, private_pension_income=20_000)], [P(45, 20_000)], [S(20, home=True)]]), 3, 20_000, 0, 0),
    ("D entered, rented: mother 60 20k, brother 36 45k", dict(units=[[P(60, 20_000)], [P(36, 45_000)], [S(20, home=True)]], tenure=R), 2, 20_000, 0, 0),
    ("D entered, rented: mother 48 20k, lodger 55 45k", dict(units=[[P(48, 20_000)], [P(55, 45_000)], [S(20, home=True)]], tenure=R), 2, 20_000, 0, 0),
    ("D entered, rented: mother 48 20k, lodger 40 45k", dict(units=[[P(48, 20_000)], [P(40, 45_000)], [S(20, home=True)]], tenure=R), 2, 20_000, 0, 0),
    ("D entered: grandmother 70 45k, mother 45 20k rented", dict(units=[[P(70, 0, private_pension_income=45_000)], [P(45, 20_000)], [S(20, home=True)]], tenure=R), 2, 20_000, 0, 0),
    ("E couple 46/24, student 24, rented, no roles", dict(units=[[P(46, 45_000), S(24)]], tenure=R), 1, 45_000, 2, 0),
    ("E couple 60/24, owned, no roles", dict(units=[[P(60, 45_000), S(24)]]), 1, 45_000, 2, 0),
    ("E couple 46/24, rented, roles entered", dict(units=[[P(46, 45_000, is_claimant_or_partner=True), S(24, is_claimant_or_partner=True)]], tenure=R), 1, 45_000, 2, 0),
    ("three friends 20,20,20 in one family entry", dict(units=[[S(22), S(21), S(20)]], tenure=R), 2, 0, 2, 0),
    ("parent of 34, student 20, entered, rented", dict(units=[[P(34, 45_000)], [S(20, home=True)]], tenure=R), 1, 45_000, 0, 0),
    ("student 19 with 8,000 pay, both parents", dict(units=[pp + [S(19, 8_000)]]), 2, 50_000, 0, 0),
    ("student 19 with 8,000 savings income, both parents", dict(units=[pp + [S(19, savings_interest_income=8_000)]]), 2, 58_000, 0, 0),
    ("student 19 in family, entry says away", dict(units=[pp + [S(19, maintenance_loan_living_arrangement="AWAY_OUTSIDE_LONDON")]]), 2, 50_000, 2, 0),
    ("student 25 entered, parent 60", dict(units=[[P(60, 45_000)], [S(25, home=True)]]), 1, 0, 0, 0),
    ("student couple at a parent's, entered", dict(units=[[P(48, 45_000)], [S(22, home=True), P(23, 15_000)]]), 1, 15_000, 0, 0),
    ("two students in family, one of them entered", dict(units=[pp + [S(20, home=True), S(19)]]), 3, 50_000, 0, 0),
    ("London, both parents 50k", dict(units=[pp + [S(19)]], region="LONDON"), 2, 50_000, 0, 0),
    ("Travel: entered, rented, parent 45k, sister 10", dict(units=[[P(48, 45_000), P(10)], [S(20, home=True, would_claim_travel_grant=True, travel_grant_abroad_placement=True, travel_grant_eligible_expenses=3_000)]], tenure=R), 2, 45_000 - 1130, 0, 0),
] + [(f"{r}, both parents 50k", dict(units=[pp + [S(19)]], region=r), 2, None, 0, 0) for r in ("SCOTLAND", "WALES", "NORTHERN_IRELAND")]


def test_table(tmp_path):
    jobs = [dict(year=2024, homes=[h[1]], also=["travel_grant"]) for h in H]
    m, b = both(tmp_path, jobs)
    L = ["home | main income place loan | here income place loan | law | verdict"]
    for (lab, home, i, inc, pl, sp), x, z in zip(H, m, b):
        law = 0 if inc is None else loan(2024, inc, pl, sp)
        a, c = x["maintenance_loan"][i], z["maintenance_loan"][i]
        v = "same" if a == c else ("FURTHER" if abs(c - law) > abs(a - law) + 0.01 else "nearer")
        L.append(f"{lab} | {x['maintenance_loan_household_income'][i]:.0f} {x['place'][i][:6]} {a:.0f} | {z['maintenance_loan_household_income'][i]:.0f} {z['place'][i][:6]} {c:.0f} | {law} | {v}" + (f" travel {x['travel_grant'][i]:.0f}->{z['travel_grant'][i]:.0f}" if x["travel_grant"][i] else ""))
    pytest.fail("\n".join(L))
