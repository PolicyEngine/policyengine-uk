import math, os, pickle, random, shutil, subprocess, sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pytest
HERE = Path(__file__).parent / "zz_l2"
V = ["main", "branch", "fix"]
G = "charitable_investment_gifts"; CPS = "gov.contrib.cps.marriage_tax_reforms."; SPAN = "2015-01-01.2030-12-31"
SPLIT = {CPS + "marriage_neutral_it.neutralise_income_tax": {SPAN: True}, CPS + "marriage_neutral_it.max_child_age": {SPAN: 5}}
REG = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_EAST"]
LIM = [50_000, 50_270, 60_000, 80_000, 100_000, 125_140, 150_000, 70_000, 60_200, 100_002]
NAMES = ["adjusted_net_income", "net_income", "allowances", "personal_allowance", "unused_personal_allowance", "savings_allowance", "earned_taxable_income", "income_tax", "CB_HITC", "marriage_allowance", "tax_free_childcare_meets_income_requirements", "extended_childcare_entitlement_meets_income_requirements", "pension_annual_allowance", "student_loan_repayment", "capital_gains_tax", "national_insurance", "is_higher_earner", "is_claimant_or_partner"]
FAM = ["child_benefit", "universal_credit", "pension_credit", "housing_benefit", "tax_free_childcare", "extended_childcare_entitlement"]
Z = dict(pay=0, pen=0, sav=0, div=0, gift=0, ga=0, ras=0, emp=0)
def q(r, x): return x if r.random() < .6 else x // 100 * 100
def adult(r, y, age, donor):
    a = dict(Z, age=age); base = int(100 * math.exp(r.gauss(11.0, .8)))
    if donor:
        k = r.random(); a["gift"] = r.randint(1, 100) if k < .08 else q(r, r.randint(100, 2_000_000)) if k < .55 else q(r, r.randint(100, base + 100)) if k < .9 else base + r.randint(0, 4_000_000)
        if r.random() < .3: a["ga"] = 4 * r.randint(1, 150_000)
        if r.random() < .25 and age < 74: a["ras"] = r.randint(1, 360_000)
        if r.random() < .5: base = r.choice(LIM) * 100 + r.choice([0, 0, 0, 1, -1, 100, -100]) + a["gift"] + a["ga"] * 5 // 4 + a["ras"]
        a["pen"] = base
        if r.random() < .3: d = min(max(0, base - a["gift"]), r.randint(1, 3_000_000)); a["div"] = d; a["pen"] -= d
        if r.random() < .3: d = min(max(0, a["pen"] - a["gift"]), r.randint(1, 1_500_000)); a["sav"] = d; a["pen"] -= d
    else:
        a["pay"] = q(r, base if r.random() < .7 else r.randint(0, 3_000_000))
    return a
def draw(y, n, seed, cps=False):
    r = random.Random(seed * 1000 + y); hs = []
    for i in range(n):
        fams = []
        for f in range(1 + (r.random() < .15 and not cps)):
            age = r.randint(22, 72); two = cps or r.random() < .65; ad = [adult(r, y, age, r.random() < .75)]
            if two:
                g = r.randint(20, 32) if r.random() < .2 else r.randint(0, 15)
                ad.append(adult(r, y, max(20, age - g) if r.random() < .5 else age + g, r.random() < .3))
                if not any(a["gift"] for a in ad) and r.random() < .5: ad[1] = adult(r, y, ad[1]["age"], True)
            r.shuffle(ad)
            kids = [dict(age=r.choice([1, 2, 3, 4, 9, 14] if not cps else [1, 3]), div=0) for _ in range(r.choice([0, 1, 1, 2]) if not cps else 1)]
            if kids and not cps and r.random() < .15: kids.append(dict(age=17, div=r.randint(4_000_000, 12_000_000)))
            m = r.random()
            fams.append(dict(ad=ad, kids=kids, two=two, flag="cp" if cps or m < .25 else "parent" if m < .5 else "none", married=two and (cps or r.random() < .7), opt=not cps and r.random() < .1))
        hs.append(dict(reg=r.choice(REG), fams=fams))
    return hs
def twin(hs):
    out = []
    for h in hs:
        fs = []
        for f in h["fams"]:
            ad = []
            for a in f["ad"]:
                a = dict(a); g = a["gift"]; a["gift"] = 0
                for k in ("pen", "sav", "div", "pay"): t = min(g, a[k]); a[k] -= t; g -= t
                ad.append(a)
            fs.append(dict(f, ad=ad))
        out.append(dict(h, fams=fs))
    return out
def nogift(hs): return [dict(h, fams=[dict(f, ad=[dict(a, gift=0) for a in f["ad"]]) for f in h["fams"]]) for h in hs]
KEY = dict(pay="employment_income", pen="private_pension_income", sav="savings_interest_income", div="dividend_income", gift=G, ga="gift_aid", ras="personal_pension_contributions", emp="employee_pension_contributions")
def sit(y, hs):
    P, B, H, rows = {}, {}, {}, []
    for i, h in enumerate(hs):
        hm = []
        for j, f in enumerate(h["fams"]):
            m = []
            for t, kind in ((f["ad"], "a"), (f["kids"], "c")):
                for k, a in enumerate(t):
                    n = f"h{i}f{j}{kind}{k}"; m.append(n); rows.append((i, j, kind, k))
                    e = {KEY[x]: a[x] / 100 for x in KEY} if kind == "a" else dict(dividend_income=a["div"] / 100)
                    e["age"] = a["age"]
                    if a["age"] == 17: e["current_education"] = "UPPER_SECONDARY"
                    if kind == "c": e["childcare_expenses"] = 3000 if a["age"] < 5 else 0
                    if kind == "a" and a["age"] < 35: e.update(student_loan_plan="PLAN_2", student_loan_balance=30000)
                    if f["flag"] == "cp": e["is_claimant_or_partner"] = kind == "a"
                    if f["flag"] == "parent": e["is_parent"] = kind == "a" and bool(f["kids"])
                    P[n] = {x: {y: v} for x, v in e.items()}
            B[f"b{i}_{j}"] = dict(members=m, is_married={y: f["married"]}, would_claim_child_benefit={y: True}, child_benefit_opts_out={y: f["opt"]}); hm += m
        H[f"h{i}"] = dict(members=hm, region={y: h["reg"]})
    return dict(people=P, benunits=B, households=H), rows
def fill(sits):
    """An input entered for one family only reads as its default for the others: enter the flags family by family in separate simulations."""
def ani(a): return max(0, a["pay"] + a["pen"] + a["sav"] + a["div"] - a["emp"] - a["gift"]) - a["ga"] * 5 // 4 - a["ras"]
def pct(y, x):
    lo, w = (5_000_000, 10000) if y < 2024 else (6_000_000, 20000)
    return min(100, max(0, (x - lo) // w))
def pa_law(y, x): return max(0, {2015: 10600, 2016: 11000, 2017: 11500, 2018: 11850, 2019: 12500, 2020: 12500}.get(y, 12570) - max(0, x - 10_000_000) // 200)
def payer(f, got=None):
    v = [(ani(a), a["age"], -k) for k, a in enumerate(f["ad"])]
    return -max(v)[2]
def test_wide(tmp_path):
    root = Path(__file__).parents[2]
    for v in V:
        shutil.copytree(root / "policyengine_uk", tmp_path / v / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"))
        for f in (HERE / v).rglob("*.py"):
            t = tmp_path / v / f.relative_to(HERE / v); t.parent.mkdir(parents=True, exist_ok=True); shutil.copy(f, t)
    def run(a):
        v, tag, job = a
        d = tmp_path / v; i, o = d / f"{tag}.in", d / f"{tag}.out"
        pickle.dump(job, open(i, "wb")); shutil.copy(HERE / "run.py", d / "run_one.py")
        r = subprocess.run([sys.executable, str(d / "run_one.py"), str(i), str(o)], capture_output=True, text=True, cwd=d, env=dict(os.environ, PYTHONPATH=str(d)))
        assert r.returncode == 0, r.stderr[-1500:]
        assert str(d) in r.stdout
        return pickle.load(open(o, "rb"))
    jobs, D = [], {}
    for y in range(2015, 2031):
        for flag in ():
            hs = [h for h in draw(y, 150, 11) if True]
            # homes whose first family has this kind of flag; the other family takes the same kind
            hs = [dict(h, fams=[dict(f, flag=flag) for f in h["fams"]]) for h in hs if h["fams"][0]["flag"] == flag]
            D[y, flag] = hs; A = NAMES + FAM + ["household_net_income"]
            s, rows = sit(y, hs); T, _ = sit(y, twin(hs)); N, _ = sit(y, nogift(hs))
            ent = {"adjusted_net_income": [(ani(hs[i]["fams"][j]["ad"][k]) if t == "a" else hs[i]["fams"][j]["kids"][k]["div"]) / 100 for i, j, t, k in rows]}
            for v in V:
                job = {"gift": (y, s, None, {}, A), "entered": (y, s, None, ent, NAMES), "nogift": (y, N, None, {}, A)}
                if v == "main": job["twin"] = (y, T, None, {}, A)
                if v == "fix":
                    if y % 2: continue
                    job.pop("nogift"); job.pop("entered")
                jobs.append((v, f"{y}{flag}", job))
        hs = draw(y, 50, 23, True); D[y, "cps"] = hs; s, rows = sit(y, hs); T, _ = sit(y, twin(hs))
        for v in V[:2]:
            job = {"gift": (y, s, SPLIT, {}, NAMES)}
            if v == "main": job["twin"] = (y, T, SPLIT, {}, NAMES)
            jobs.append((v, f"{y}cps", job))
    big = []
    for v in V:
        mine = [(t, job) for w, t, job in jobs if w == v]; n = {"main": 2, "branch": 1, "fix": 1}[v]
        for c in range(n): big.append((v, f"chunk{c}", {(t, k): x for t, job in mine[c::n] for k, x in job.items()}))
    big.sort(key=lambda b: -len(b[2])); res = defaultdict(dict)
    with ThreadPoolExecutor(4) as pool:
        for (v, _, _), r in zip(big, pool.map(run, big)):
            for (t, k), x in r.items(): res[v, t][k] = x
    out, cnt, eg, lose = [], defaultdict(Counter), defaultdict(list), Counter()
    err = [f"ERR {k} {n} {z}" for k, r in res.items() for n, z in r.items() if isinstance(z, str)]
    if err: pytest.fail("\n".join(err[:20]))
    same = Counter()
    for (y, flag), hs in D.items():
        rows = sit(y, hs)[1]; first = {}
        for n, (i, j, t, k) in enumerate(rows): first.setdefault((i, j), []).append(n)
        fams = list(first)
        M = res["main", f"{y}{flag}"]; W = M["twin"]
        for v in V[1:]:
            if (v, f"{y}{flag}") not in res: continue
            R = res[v, f"{y}{flag}"]
            if "nogift" in R:
                for nm in R["nogift"]: same["no gift: results compared"] += len(R["nogift"][nm]); same["no gift: differ"] += int((R["nogift"][nm] != M["nogift"][nm]).sum())
            giver = {(i, j): any(a["gift"] for a in hs[i]["fams"][j]["ad"]) for i, j in fams}
            for n, (i, j, t, k) in enumerate(rows):
                if not giver[i, j] and flag != "cps":
                    for nm in NAMES: same[f"{v} non-giving family beside givers"] += 1; same[f"{v} non-giving: differ {nm}"] += R["gift"][nm][n] != M["gift"][nm][n]
            for kind in ("gift", "entered"):
                if kind not in R: continue
                g0, g1 = M[kind], R[kind]
                for b, (i, j) in enumerate(fams):
                    f = hs[i]["fams"][j]; ns = first[i, j]; tot0 = tot1 = 0
                    if not giver[i, j]: continue
                    c0, c1 = (math.floor(round(x["child_benefit"][b], 2)) if kind == "gift" and flag != "cps" else None for x in (g0, g1)); 
                    liable = payer(f)
                    chs0 = chs1 = rt0 = rt1 = 0
                    for n in ns:
                        _, _, t, k = rows[n]; a = f["ad"][k] if t == "a" else None
                        law = {}
                        if t == "a" and flag != "cps": law = {"adjusted_net_income": ani(a) / 100, "personal_allowance": pa_law(y, ani(a)), "tax": W["income_tax"][n] - W["CB_HITC"][n]}
                        elif t == "c" and flag != "cps": law = {"tax": W["income_tax"][n] - W["CB_HITC"][n]}
                        else: law = {"adjusted_net_income": W["adjusted_net_income"][n], "personal_allowance": W["personal_allowance"][n], "CB_HITC": W["CB_HITC"][n], "tax": W["income_tax"][n] - W["CB_HITC"][n]}
                        if kind == "gift" and flag != "cps":
                            w0 = math.floor(pct(y, ani(a)) * c0 / 100) if t == "a" and k == liable else 0; w1 = math.floor(pct(y, ani(a)) * c1 / 100) if t == "a" and k == liable else 0
                            e0, e1 = abs(g0["CB_HITC"][n] - w0), abs(g1["CB_HITC"][n] - w1); chs0 += g0["CB_HITC"][n]; chs1 += g1["CB_HITC"][n]; rt0 += w0; rt1 += w1
                            cl = "nearer" if e1 < e0 - .07 else "FURTHER" if e1 > e0 + .07 else "same"; cnt[v, kind, flag if flag == "cps" else "", "charge"][cl] += 1; cnt[v, kind, flag if flag == "cps" else "", "charge"]["still wrong"] += e1 > .07
                            if cl == "FURTHER": eg[v, kind, "charge"].append(f"{y} {flag} {hs[i]['reg'][:3]} married {f['married']} {[(x['age'], x['pay']/100, x['pen']/100, x['sav']/100, x['div']/100, x['gift']/100, x['ga']/100, x['ras']/100) for x in f['ad']]} kids {[(x['age'], x['div']/100) for x in f['kids']]} who {t}{k} main {g0['CB_HITC'][n]} here {g1['CB_HITC'][n]} right {w1}")
                        for nm, w in law.items():
                            x0, x1 = (g[nm][n] if nm != "tax" else g["income_tax"][n] - g["CB_HITC"][n] for g in (g0, g1))
                            tol = .07; e0, e1 = abs(x0 - w), abs(x1 - w)
                            if nm == "tax" and a and y >= 2029: tol = .5
                            cl = "nearer" if e1 < e0 - tol else "FURTHER" if e1 > e0 + tol else "same"; key = (v, kind, flag if flag == "cps" else "", nm); cnt[key][cl] += 1; cnt[key]["still wrong"] += e1 > tol
                            if cl == "FURTHER": eg[v, kind, nm + (" cps" if flag == "cps" else "")].append(f"{y} {flag} {hs[i]['reg'][:3]} {[(x['age'], x['pay']/100, x['pen']/100, x['sav']/100, x['div']/100, x['gift']/100, x['ga']/100, x['ras']/100) for x in f['ad']]} who {t}{k} main {x0:.2f} here {x1:.2f} right {w:.2f}")
                    if kind == "gift" and flag != "cps":
                        e0, e1 = abs(chs0 - rt0), abs(chs1 - rt1); cnt[v, kind, "", "family charge"]["FURTHER" if e1 > e0 + .07 else "nearer" if e1 < e0 - .07 else "same"] += 1; cnt[v, kind, "", "family charge"]["still wrong"] += e1 > .07
            if flag != "cps":
                for i in range(len(hs)):
                    d = R["gift"]["household_net_income"][i] - M["gift"]["household_net_income"][i]
                    lose[v, "homes that lose" if d < -.5 else "gain" if d > .5 else "same"] += 1
                    if d < -.5: eg[v, "HNI", "lose"].append(f"{y} {flag} {hs[i]} {d:.2f}"[:700])
    out.append(f"SAME {dict(same)}"); out.append(f"LOSE {dict(lose)}")
    for k, c in cnt.items(): out.append(f"CNT {k} {dict(c)}")
    for k, e in eg.items(): out += [f"EG {k} n={len(e)} {t}" for t in e[:7]]
    pytest.fail("\n".join(out))

def test_new_tests_on_main(tmp_path):
    T = Path(__file__).parent
    out = []
    for f, k in (("test_share_gifts_net_income.py", None), ("test_income_tax_allocation.py", "gift or held_error"), ("test_cps_marriage_tax_reforms.py", "gift or unpooled_tapered")):
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:xdist", "-p", "no:cacheprovider", "--tb=no", "-rf", str(T / f)] + (["-k", k] if k else []), capture_output=True, text=True, cwd=T.parents[1])
        L = r.stdout.splitlines(); out.append(f"NEW {f}: {L[-1] if L else r.stderr[-300:]}"); out += [f"  {x[:150]}" for x in L if x.startswith("FAILED")]
    pytest.fail("\n".join(out))
def test_2015(tmp_path):
    root = Path(__file__).parents[2]
    def one(p, **f): 
        m = list(p); return dict(people={k: {a: {2015: b} for a, b in v.items()} for k, v in p.items()}, benunits={"f": dict(members=m, would_claim_child_benefit={2015: True})}, households={"h": dict(members=m, region={2015: "LONDON"})})
    job = {}
    for dv, g in ((54000, 6000), (108000, 12000), (90000, 10000), (52000, 1000), (100000, 1000), (30000, 100)):
        for pay in (0, 20000 if dv == 30000 else 0):
            job[f"dividend {dv} pay {pay} gift {g}: law ANI {dv * 10 / 9 + pay - g:.2f}"] = (2015, one({"a": dict(age=40, dividend_income=dv, employment_income=pay, **{G: g}), "c": dict(age=5)}), None, {}, ["adjusted_net_income", "CB_HITC", "personal_allowance", "income_tax", "child_benefit"])
    out = []
    for v in V:
        d = tmp_path / v
        shutil.copytree(root / "policyengine_uk", d / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"))
        for f in (HERE / v).rglob("*.py"): t = d / f.relative_to(HERE / v); t.parent.mkdir(parents=True, exist_ok=True); shutil.copy(f, t)
        pickle.dump(job, open(d / "i", "wb")); shutil.copy(HERE / "run.py", d / "run_one.py")
        r = subprocess.run([sys.executable, str(d / "run_one.py"), str(d / "i"), str(d / "o")], capture_output=True, text=True, cwd=d, env=dict(os.environ, PYTHONPATH=str(d)))
        assert r.returncode == 0 and str(d) in r.stdout, r.stderr[-1500:]
        for k, z in pickle.load(open(d / "o", "rb")).items(): out.append(f"Y15 {k} {v}: {z if isinstance(z, str) else {a: float(b[0]) for a, b in z.items()}}")
    pytest.fail("\n".join(sorted(out)))

def singles(y, rows, reg):
    """rows: dict of pence amounts; one adult and a child each, Child Benefit entered as 1,000."""
    pe, bu, ho = {}, {}, {}
    for i, a in enumerate(rows):
        n = f"p{i}"; pe[n] = {"age": {y: a.get("age", 45)}, **{k: {y: v / 100} for k, v in a.items() if k != "age"}}
        pe[n + "c"] = {"age": {y: 8}}
        bu["b" + n] = {"members": [n, n + "c"], "child_benefit": {y: 1000}}; ho["h" + n] = {"members": [n, n + "c"], "region": {y: reg[i % len(reg)]}}
    return dict(people=pe, benunits=bu, households=ho)
REG = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
def build(tmp_path):
    root = Path(__file__).parents[2]
    for v in V:
        shutil.copytree(root / "policyengine_uk", tmp_path / v / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"))
        for f in (HERE / v).rglob("*.py"):
            t = tmp_path / v / f.relative_to(HERE / v); t.parent.mkdir(parents=True, exist_ok=True); shutil.copy(f, t)
def runall(tmp_path, jobs):
    def run(a):
        v, tag, job = a
        d = tmp_path / v; i, o = d / f"{tag}.in", d / f"{tag}.out"
        pickle.dump(job, open(i, "wb")); shutil.copy(HERE / "run.py", d / "run_one.py")
        r = subprocess.run([sys.executable, str(d / "run_one.py"), str(i), str(o)], capture_output=True, text=True, cwd=d, env=dict(os.environ, PYTHONPATH=str(d)))
        assert r.returncode == 0, r.stderr[-1500:]
        assert str(d) in r.stdout
        return pickle.load(open(o, "rb"))
    with ThreadPoolExecutor(4) as pool:
        return dict(zip([(v, t) for v, t, _ in jobs], pool.map(run, jobs)))
Q = ["adjusted_net_income", "personal_allowance", "income_tax", "savings_allowance", "marriage_allowance", "CB_HITC"]
def couples(y, rows, reg):
    pe, bu, ho = {}, {}, {}
    for i, a in enumerate(rows):
        n = f"p{i}"; ma = i % 2 == 0
        pe[n] = {"age": {y: 60}, "would_claim_marriage_allowance": {y: ma}, **{k: {y: v / 100} for k, v in a.items()}}
        pe[n + "s"] = {"age": {y: 60}, "would_claim_marriage_allowance": {y: ma}}
        bu["b" + n] = {"members": [n, n + "s"], "is_married": {y: True}}; ho["h" + n] = {"members": [n, n + "s"], "region": {y: reg[i % len(reg)]}}
    return dict(people=pe, benunits=bu, households=ho)

Q = ["adjusted_net_income", "personal_allowance", "income_tax", "savings_allowance", "marriage_allowance", "CB_HITC"]
def test_psa(tmp_path):
    build(tmp_path); jobs, D, out = [], {}, []
    for y, L in {2017: 4_500_000, 2019: 5_000_000, 2022: 5_027_000, 2026: 5_027_000, 2028: 5_027_000}.items():
        r = random.Random(950 + y); rows, tw = [], []
        for n in range(1200):
            tot = L + r.choice([1, 1, 1, 0, -1, 2]); pre = 10_000_000 + (r.randint(1, 30_000) if n % 2 else r.randint(-4_000_000, 2_000_000)); s = r.randint(150_000, 1_500_000); g = pre - tot
            a = {G: g, "savings_interest_income": s}; k = "private_pension_income" if n % 3 else "dividend_income"; a[k] = pre - s
            if n % 3 == 2: dv = r.randint(1, 1_000_000); a["dividend_income"] = dv; a[k] = pre - s - dv
            if a[k] < g: a[k] += 0; 
            rows.append(a); tw.append({**a, G: 0, k: a[k] - g})
        ok = [i for i in range(1200) if min(tw[i].values()) >= 0]; rows = [rows[i] for i in ok]; tw = [tw[i] for i in ok]; D[y] = (rows, L)
        for v in V: jobs.append((v, f"psa{y}", {"x": (y, couples(y, rows, REG[:4]), None, {}, Q), **({"right": (y, couples(y, tw, REG[:4]), None, {}, Q)} if v == "main" else {})}))
    res = runall(tmp_path, jobs)
    for y, (rows, L) in D.items():
        w, m = res["main", f"psa{y}"]["right"], res["main", f"psa{y}"]["x"]
        for v in V[1:]:
            z = res[v, f"psa{y}"]["x"]; c = Counter(); eg = []
            if isinstance(z, str) or isinstance(m, str) or isinstance(w, str): out.append(f"PSA {y} {v} ERR {str(z)[:200]}"); continue
            for i, a in enumerate(rows):
                j = 2 * i; tot = a["savings_interest_income"] + a.get("dividend_income", 0) + a.get("private_pension_income", 0) - a[G]
                hand = 1000 if tot <= L else 500
                if w["savings_allowance"][j] != hand: c["left out: the same home without the gift is itself wrong"] += 1; continue
                c["homes"] += 1; high = tot + a[G] > 10_000_000
                e0, e1 = abs(m["income_tax"][j] - w["income_tax"][j]), abs(z["income_tax"][j] - w["income_tax"][j])
                for q in Q[1:]: c["wrong " + q] += int(abs(z[q][j] - w[q][j]) > .07); c["main wrong " + q] += int(abs(m[q][j] - w[q][j]) > .07)
                if e1 > e0 + .07:
                    sa, ma = z["savings_allowance"][j] != w["savings_allowance"][j], z["marriage_allowance"][j] != w["marriage_allowance"][j]
                    c[f"TAX FURTHER savings {int(sa)} marriage {int(ma)} before gift over 100,000 {int(high)}"] += 1
                    if len(eg) < 4 or (ma and c["eg"] < 3): c["eg"] += int(ma); eg.append(f"{REG[i % 4]} ma {i % 2 == 0} {a} tax main {m['income_tax'][j]:.2f} {v} {z['income_tax'][j]:.2f} right {w['income_tax'][j]:.2f} psa {m['savings_allowance'][j]} {z['savings_allowance'][j]} {w['savings_allowance'][j]} MA {m['marriage_allowance'][j]} {z['marriage_allowance'][j]} {w['marriage_allowance'][j]}")
                elif e1 < e0 - .07: c["tax nearer"] += 1
            out.append(f"PSA {y} {v} {dict(c)}"); out += [f"PSAEG {y} {v} {t}" for t in eg]
    pytest.fail("\n".join(out))
def test_big(tmp_path):
    build(tmp_path); jobs, big, out = [], {}, []
    for y, limits in {2022: [50000, 60000, 100000, 125140], 2026: [60000, 80000, 100000, 125140]}.items():
        r = random.Random(577 + y)
        for form in ("5,000-100,000", "100,000-400,000", "whole"):
            rows, truth = [], []
            for lim in limits:
                for _ in range(150):
                    for d in (-1, 0, 1):
                        tot = lim * 100 + d
                        if form == "whole": g = r.randint(262_144 - lim, 400_000) * 100; tot = lim * 100 + 100 * d
                        else: g = r.randint(500_000, 10_000_000) if form[0] == "5" else r.randint(10_000_000, 40_000_000)
                        rows.append({"age": 66, G: g, "private_pension_income": tot + g}); truth.append((lim, d, tot))
            big[y, form] = (rows, truth)
            for v in V: jobs.append((v, f"big{y}{form[:5]}", {"x": (y, singles(y, rows, REG[:4]), None, {}, ["adjusted_net_income", "personal_allowance", "CB_HITC", "income_tax"])}))
    res = runall(tmp_path, jobs)
    for (y, form), (rows, truth) in big.items():
        m = res["main", f"big{y}{form[:5]}"]["x"]
        for v in V[1:]:
            z = res[v, f"big{y}{form[:5]}"]["x"]; c = Counter(); eg = []
            for i, (lim, d, tot) in enumerate(truth):
                j = 2 * i; cb = pct(y, tot) * 10; pa = pa_law(y, tot); inc = tot <= 10_000_000
                f = lambda x: [abs(x["CB_HITC"][j] - cb) > .01, abs(x["personal_allowance"][j] - pa) > .01, (x["adjusted_net_income"][j] <= 100000) != inc]
                for q, b, b0 in zip(("charge", "pa", "childcare"), f(z), f(m)):
                    c[f"{q}@{lim}{d:+}"] += int(b); c["FURTHER " + q] += int(b and not b0)
                    if b and not b0 and len(eg) < 3: eg.append(f"{q} {rows[i]} ani {z['adjusted_net_income'][j]:.4f} should {tot/100}")
            out.append(f"BIG {y} {form} {v} {dict(+c)}"); out += [f"BIGEG {y} {form} {v} {t}" for t in eg]
    pytest.fail("\n".join(out))
