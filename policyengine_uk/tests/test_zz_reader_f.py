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
    r["place"] = [str(x) for x in sim.calculate("maintenance_loan_living_arrangement", y)]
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


def test_table(tmp_path):
    jobs = []; meta = []
    for y in range(2015, 2031):
        for route in ("family", "entered"):
            hs = []
            for pay in (0, 1, 3_000, 8_000, 26_000):
                for extra in ({}, {"savings_interest_income": 2_000}, {"trading_loss": 4_000}, {"trading_loss": 4_000, "savings_interest_income": 9_000}, {"self_employment_income": 5_000}, {"employee_pension_contributions": 500} if pay > 500 else {}):
                    s = dict(age=20, employment_income=pay, in_HE=True, **extra)
                    p = dict(age=48, employment_income=45_000)
                    if route == "entered":
                        s["maintenance_loan_living_arrangement"] = "LIVING_WITH_PARENTS"; u = [[p], [s]]
                    else:
                        u = [[p, dict(age=47, employment_income=0), s]]
                    hs.append(dict(units=u, tenure="RENT_PRIVATELY", region="LONDON" if pay == 3_000 else "NORTH_WEST")); meta.append((y, route, pay, extra))
            jobs.append(dict(year=y, homes=hs, also=["net_income"]))
    m, b = both(tmp_path, jobs)
    L = []; n = keep = wrong = 0; it = iter(meta)
    from collections import Counter
    c = Counter()
    for j, x, z in zip(jobs, m, b):
        i = 0
        for h in j["homes"]:
            size = sum(map(len, h["units"])); i += size; q = i - 1
            y, route, pay, extra = next(it); n += 1
            own = x["net_income"][q]
            earner = (pay > 0 or "self_employment_income" in extra) and own > 0
            a, d = x["maintenance_loan"][q], z["maintenance_loan"][q]
            if earner:
                keep += a == d; wrong += a != d
                if a != d: L.append(f"EARNER MOVED {y} {route} {pay} {extra} {a} {d}")
            else:
                law = loan(y, 45_000 + own, 0) if y >= 2016 else None
                if law is not None and abs(d - law) > 1: L.append(f'{y} {route} {pay} {extra} own {own} main {a} here {d} law {law} income {z["maintenance_loan_household_income"][q]} {z["place"][q]}')
                c[(route, "right" if law is not None and abs(d - law) <= 1 else ("2015" if law is None else "WRONG"), "main right" if law is not None and abs(a - law) <= 1 else "main off")] += 1
    pytest.fail("\n".join([f"students {n}, earners unchanged {keep}, moved {wrong}", str(dict(c))] + L[:30]))
