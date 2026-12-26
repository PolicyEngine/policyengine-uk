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

from collections import defaultdict


def draw(rng, entered, tenured, year):
    """One home whose members' ties are known: people, kinds, and for each student the law's income, place, special."""
    pay = lambda lo=0: rng.choice([0, 0, 5_000, 12_000, 20_000, 25_000, 26_000, 28_000, 35_000, 50_000, rng.randrange(1, 90_000)]) if rng.random() < .85 else lo
    kind = rng.choice(["in_family", "in_family", "in_family", "own_unit", "own_unit", "own_unit", "flat", "lodger", "student_couple", "lone_mother", "two_students", "three_gen"])
    region = rng.choice(["NORTH_WEST", "LONDON", "SOUTH_WEST"] * 3 + ["SCOTLAND", "WALES", "NORTHERN_IRELAND"])
    tags, units, students = set(), [], []
    sage = rng.choice([18, 19, 19, 20, 21, 22, 23, 24, 24, 25, 26, 29])
    smax = max(sage, 18)
    spay = rng.choice([0, 0, 0, 0, 1, 3_000, 8_000])
    sother = rng.choice([0, 0, 0, 2_000, 9_000])
    strade = rng.choice([0, 0, 0, 0, -4_000, 5_000])
    st = dict(age=sage, employment_income=spay, in_HE=True, savings_interest_income=sother)
    if strade > 0: st["self_employment_income"] = strade
    if strade < 0: st["trading_loss"] = -strade
    own = max(0, sother - (max(0, -strade - spay) if strade < 0 else 0))
    earns = spay > 0 or strade > 0
    if earns: tags.add("student has pay")
    pa = sage + rng.choice([20, 24, 28, 30, 34, 35, 36, 40])
    couple = rng.random() < .6
    a, b = pay(), pay()
    pen = rng.choice([0, 0, 0, 2_000, 6_000])
    father = dict(age=pa, employment_income=a)
    if pen and a > pen: father["employee_pension_contributions"] = pen
    else: pen = 0
    parents = [father] + ([dict(age=pa - 2, employment_income=b)] if couple else [])
    inc = a - pen + (b if couple else 0)
    sibs = []
    if rng.random() < .5:
        for x in rng.sample([4, 7, 9, 12, 14, 15, 16, 17], rng.choice([1, 1, 2, 3, 5])):
            sibs.append(dict(age=x, employment_income=rng.choice([0, 0, 4_000, 9_000]) if x >= 16 else 0))
    ded = 1130 * len(sibs)
    if sibs: tags.add("other children")
    if any(s["employment_income"] for s in sibs): tags.add("sibling pay")
    if pen: tags.add("parent pension")
    indep = sage >= 25
    if indep: tags.add("25 or over")
    home, special = 0, False
    if kind == "in_family":
        units = [parents + [st] + sibs]
    elif kind == "own_unit":
        units = [parents + sibs, [st]]
    elif kind == "two_students":
        s2 = dict(age=19, employment_income=0, in_HE=True)
        units = [parents + sibs, [st], [s2]]
    elif kind == "three_gen":
        g = pa + 25
        units = [[dict(age=g, employment_income=0, private_pension_income=rng.choice([10_000, 30_000, 45_000]))] + ([dict(age=g - 1, employment_income=0, private_pension_income=8_000)] if rng.random() < .5 else []), parents + sibs, [st]]
    elif kind == "flat":
        units = [[dict(age=rng.randrange(19, 33), employment_income=pay())], [st]]; home, inc, ded, indep = 2, 0, 0, True; tags -= {"other children", "sibling pay", "parent pension"}
    elif kind == "lodger":
        units = [parents, [st]]; home, inc, ded, indep = 2, 0, 0, None; tags -= {"other children", "sibling pay"}
    elif kind == "student_couple":
        pi = rng.choice([0, 15_000, 32_000])
        units = [parents + sibs, [st, dict(age=sage + 1, employment_income=pi)]]; indep = True; own_partner = pi
    else:
        st["is_parent"] = True
        units = [parents + sibs, [st, dict(age=1, employment_income=0)]]; indep = True; special = True
    if kind == "lodger":   # their own parents' income is not in the home and cannot be entered: compare with main only
        law_inc = None
    elif kind == "student_couple": law_inc = own + own_partner
    elif indep: law_inc = own - (1130 if kind == "lone_mother" else 0)
    else: law_inc = own + inc - ded
    truth = []
    for u in units:
        for p in u:
            if p.get("in_HE"):
                p2 = p is not st
                li = (inc - ded) if p2 else law_inc
                truth.append((law_inc if not p2 else li, home, special and not p2, p))
    if entered:
        for t in truth: t[3]["maintenance_loan_living_arrangement"] = ["LIVING_WITH_PARENTS", "", "AWAY_IN_LONDON" if region == "LONDON" else "AWAY_OUTSIDE_LONDON"][t[1]]
    out = dict(units=units, region=region)
    if tenured: out["tenure"] = rng.choice(["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE", "RENT_PRIVATELY", "RENT_FROM_COUNCIL"])
    england = region not in ("SCOTLAND", "WALES", "NORTHERN_IRELAND")
    laws = []
    for li, h, sp, _ in truth:
        if not england: laws.append(0)
        elif li is None: laws.append(None)
        else: laws.append(loan(year, li, h if h == 0 else (1 if region == "LONDON" else 2), sp))
    return out, kind, tags, laws


def test_table(tmp_path):
    rng = random.Random(3743)
    jobs, meta = [], []
    for year in range(2015, 2031):
        for entered in (0, 1):
            for ten in (0, 1):
                hs = [draw(rng, entered, ten, year) for _ in range(45)]
                jobs.append(dict(year=year, homes=[h[0] for h in hs])); meta.append((year, entered, ten, hs, ""))
    for path, val in (("gov.dfe.maintenance_loans.full_time.maximum.living_with_parents", 12_000), ("gov.dfe.maintenance_loans.household_income.threshold", 40_000), ("gov.dfe.maintenance_loans.independent_student_age", 30)):
        for entered in (0, 1):
            hs = [draw(rng, entered, 1, 2025) for _ in range(45)]
            jobs.append(dict(year=2025, homes=[h[0] for h in hs], reform={path: {"2025": val}})); meta.append((2025, entered, 1, hs, path.split(".")[-1]))
    m, b = both(tmp_path, jobs)
    T = defaultdict(lambda: [0, 0, 0, 0, 0, 0.0, None]); RF = defaultdict(lambda: [0, 0, 0]); lost = gained = 0; n = 0; bad = []; odd = []
    for (year, ent, ten, hs, ref), x, z in zip(meta, m, b):
        i = 0
        for home, kind, tags, laws in hs:
            k = 0
            for u in home["units"]:
                for p in u:
                    if p.get("in_HE"):
                        a, c = x["maintenance_loan"][i], z["maintenance_loan"][i]; law = laws[k]; k += 1; n += 1
                        if c != a and ("student has pay" in tags and p["age"] == home["units"][-1][0]["age"]): odd.append((year, kind))
                        if ref:
                            r = RF[ref, ent]; r[0] += 1; r[1] += c < a; r[2] += c > a
                        else:
                            lost += c < a; gained += c > a
                            r = T[kind, "entered" if ent else "no entry"]
                            r[0] += 1; r[1] += a != c
                            if law is not None and year >= 2016 and a != c:
                                if abs(c - law) > abs(a - law) + .01:
                                    r[3] += 1; w = abs(c - law) - abs(a - law)
                                    bad.append((w, year, kind, ent, sorted(tags), home, a, c, law))
                                else: r[2] += 1
                                r[4] += abs(c - law) <= 1; 
                    i += 1
    L = [f"students {n}, lower {lost}, higher {gained}", "kind entry: students moved nearer FURTHER exact-by-law"]
    L += [f"{k[0]} {k[1]}: {v[0]} {v[1]} {v[2]} {v[3]} {v[4]}" for k, v in sorted(T.items())]
    L += [f"reform {k[0]} entered={k[1]}: n {v[0]} lower {v[1]} higher {v[2]}" for k, v in RF.items()]
    C = defaultdict(list)
    for r in bad: C[r[2], r[3], ", ".join(t for t in r[4])].append(r)
    L.append(f"moved though the student has pay (first student only a guess): {len(odd)}")
    L.append("FURTHER by kind, entry, tags: how many, worst extra distance, main here law year")
    for k, v in sorted(C.items(), key=lambda q: -len(q[1])):
        w = max(v, key=lambda r: r[0]); L.append(f"{k}: {len(v)}, {w[0]:.0f}, {w[6]:.0f} {w[7]:.0f} {w[8]} {w[1]}")
    L = L[:56]
    pytest.fail("\n".join(L))
