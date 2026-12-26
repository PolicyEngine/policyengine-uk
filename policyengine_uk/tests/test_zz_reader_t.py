import os, pickle, random, shutil, subprocess, sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pytest
HERE = Path(__file__).parent / "zz_reader_t"
sys.path.insert(0, str(HERE))
import homes as H
V = ["main", "branch", "fix"]
MONEY = ["adjusted_net_income", "personal_allowance", "CB_HITC", "child_benefit", "income_tax", "unused_personal_allowance", "tax_free_childcare_meets_income_requirements", "tax_free_childcare", "extended_childcare_entitlement", "household_net_income", "savings_allowance", "is_higher_earner"]
TN = ["income_tax", "CB_HITC", "adjusted_net_income", "personal_allowance", "savings_allowance", "makes_marriage_allowance_election", "student_loan_interest_rate", "capital_gains_tax", "property_finance_costs_relieved"]
def home(y, people, region="LONDON", **fam):
    m = list(people)
    return dict(people={k: {a: {y: b} for a, b in v.items()} for k, v in people.items()}, benunits={"f": dict(members=m, would_claim_child_benefit={y: True}, **{a: {y: b} for a, b in fam.items()})}, households={"h": dict(members=m, region={y: region})})
P = lambda **k: dict(age=40, **k)
K = lambda a=3, **k: dict(age=a, **k)
G = "charitable_investment_gifts"
CASES = {
 "A 2020 pay 160660.13 gift 100660.13 -> 60000.00, 1 kid": (2020, home(2020, {"a": P(employment_income=160660.13, **{G: 100660.13}), "c": K()})),
 "B 2022 pay 66000.13 gift 6000.13 -> 60000.00, 2 kids": (2022, home(2022, {"a": P(employment_income=66000.13, **{G: 6000.13}), "c": K(), "d": K(6)})),
 "C 2026 couple pay 134221.86 gift 34221.85 -> 100000.01, childcare": (2026, home(2026, {"a": P(employment_income=134221.86, childcare_expenses=0, **{G: 34221.85}), "b": P(employment_income=30000), "c": K(2, childcare_expenses=8000)}, is_married=True)),
 "D 2026 pay 131624.77 gift 6484.77 -> 125140.00": (2026, home(2026, {"a": P(employment_income=131624.77, **{G: 6484.77})})),
 "E 2026 parent 90000 gift 20000 -> 70000; child 17 with 75000 of dividends": (2026, home(2026, {"a": P(employment_income=90000, **{G: 20000}), "c": dict(age=17, dividend_income=75000, current_education="UPPER_SECONDARY")})),
 "F 2022 parents 80000 gift 25000 -> 55000 + 0; child 17 with 57000 of dividends": (2022, home(2022, {"a": P(employment_income=80000, **{G: 25000}), "b": P(), "c": dict(age=17, dividend_income=57000, current_education="UPPER_SECONDARY")}, is_married=True)),
 "G 2026 entered ANI 0, pay 12000 gift 12000": (2026, home(2026, {"a": P(employment_income=12000, adjusted_net_income=0, **{G: 12000})})),
 "G2 2026 same, ANI not entered": (2026, home(2026, {"a": P(employment_income=12000, **{G: 12000})})),
 "H 2022 SCO entered ANI 50270, sav 22309.38 div 121184.30 gift 93223.68": (2022, home(2022, {"a": P(savings_interest_income=22309.38, dividend_income=121184.3, adjusted_net_income=50270, **{G: 93223.68})}, "SCOTLAND")),
 "H2 same, ANI not entered": (2022, home(2022, {"a": P(savings_interest_income=22309.38, dividend_income=121184.3, **{G: 93223.68})}, "SCOTLAND")),
 "I 2016 pension 66000.13 gift 6000.13, 1 kid": (2016, home(2016, {"a": dict(age=62, private_pension_income=66000.13, **{G: 6000.13}), "c": K()}, "WALES")),
}
def test_wide(tmp_path):
    root = Path(__file__).parents[2]
    for v in V:
        shutil.copytree(root / "policyengine_uk", tmp_path / v / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"))
        for layer in {"main": [], "branch": ["branch"], "fix": ["branch", "fix"]}[v]:
            for f in (HERE / layer).rglob("*.py"):
                t = tmp_path / v / f.relative_to(HERE / layer); t.parent.mkdir(parents=True, exist_ok=True); shutil.copy(f, t)
    def run(v, tag, job):
        d = tmp_path / v; i, o = d / f"{tag}.in", d / f"{tag}.out"
        pickle.dump(job, open(i, "wb")); shutil.copy(HERE / "run.py", d / "run_one.py")
        r = subprocess.run([sys.executable, str(d / "run_one.py"), str(i), str(o)], capture_output=True, text=True, cwd=d, env=dict(os.environ, PYTHONPATH=str(d)))
        assert r.returncode == 0, r.stderr[-1500:]
        assert str(d) in r.stdout, r.stdout[-300:]
        return pickle.load(open(o, "rb"))
    jobs = [(v, "cases", {k: (y, s, None, {}, MONEY) for k, (y, s) in CASES.items()}) for v in V]
    # exact limits: how often a single donor with pence ends wrong
    lim = {}
    for name, y, L, kid in (("charge at 60,000", 2022, 6_000_000, 1), ("charge at 80,000", 2026, 8_000_000, 1), ("childcare at 100,000.01", 2026, 10_000_001, 1), ("allowance at 125,140", 2026, 12_514_000, 0), ("charge at 60,000", 2018, 6_000_000, 1)):
        r = random.Random(L + y); rows = []
        for band in ("gift to 5,000", "gift 5,000 to 100,000"):
            for _ in range(300):
                g = r.randint(1, 500_000) if band == "gift to 5,000" else r.randint(500_000, 10_000_000)
                rows.append((band, dict(age=45, pay=L + g, sav=0, div=0, pen=0, prop=0, loss=0, gift=g, ga=0, emp=0, ras=0, er=0, cg=0, pence=True, target="")))
        hs = [dict(region="LONDON", fams=[dict(adults=[a], kids=[dict(age=3, div=0)] * kid, opt=False, married=False)]) for _, a in rows]
        lim[name, y] = (rows, L); sit = H.situation(y, hs)[0]
        jobs += [(v, f"lim{name[:9].replace(' ', '')}{L}{y}", {"plain": (y, sit, None, {}, MONEY[:7])}) for v in V]
    # a gift acts as the same cut in pay or pension: blind, married couple's allowance, other deductions, landlords, losses, loans
    tw = {}
    for y in (2015, 2016, 2018, 2020, 2022, 2024, 2026, 2028, 2029, 2030):
        r = random.Random(77 + y); hs = []; ex = []
        for n in range(220):
            c = H.twin_couple(r, y, r.choice(["ma", "x"])); hs.append(c); e = []
            for a in c["fams"][0]["adults"]:
                x = {}
                if r.random() < .3: x["blind_persons_allowance"] = 2500
                if r.random() < .3: x["married_couples_allowance"] = 9000
                if r.random() < .15: x["other_deductions"] = r.randint(1, 3000)
                if r.random() < .15: x["covenanted_payments"] = r.randint(1, 3000)
                if r.random() < .2: x["property_income"] = r.randint(1, 30000)
                if r.random() < .2 and y < 2029: a["pay"], a["pen"] = a["pen"], 0
                e.append(x)
            ex.append(e)
        tw[y] = hs
        def sit(hh, entered=False):
            s, rows = H.situation(y, hh, True)
            for (i, j, t, k) in rows:
                if t == "a":
                    q = s["people"][f"h{i}f{j}a{k}"]
                    for name, v in ex[i][k].items(): q[name] = {y: v}
                    q["student_loan_plan"] = {y: "PLAN_2" if k else "NONE"}; q["student_loan_balance"] = {y: 50000 if k else 0}
            return s
        def cut(hh):
            out = []
            for h in hh:
                ad = []
                for a in h["fams"][0]["adults"]:
                    a = dict(a); s_ = "pay" if a["pay"] else "pen"; a[s_] -= a["gift"]; a["gift"] = 0; ad.append(a)
                out.append(dict(h, fams=[dict(h["fams"][0], adults=ad)]))
            return out
        for v in V:
            job = {"plain": (y, sit(hs), None, {}, TN)}
            if v == "main": job["right"] = (y, sit(cut(hs)), None, {}, TN)
            jobs.append((v, f"tw{y}", job))
    with ThreadPoolExecutor(4) as pool:
        res = dict(zip([(v, t) for v, t, _ in jobs], pool.map(lambda a: run(*a), jobs)))
    # entered ANI, consistent with the income the model holds
    jobs2 = []; right = {}
    for y in tw:
        base = res["main", f"tw{y}"]["right"]; right[y] = base
        s = next(j for v, t, j in jobs if v == "main" and t == f"tw{y}")["plain"][1]
        for v in V: jobs2.append((v, f"en{y}", {"plain": (y, s, None, {"adjusted_net_income": base["adjusted_net_income"]}, TN)}))
    with ThreadPoolExecutor(4) as pool:
        res.update(zip([(v, t) for v, t, _ in jobs2], pool.map(lambda a: run(*a), jobs2)))
    out = []
    for k, (y, s) in CASES.items():
        out.append(f"CASE {k}")
        n = len(s["people"])
        for v in V:
            z = res[v, "cases"][k]
            out.append(f"   {v:6} " + " ".join(f"{a}={[round(float(t), 2) for t in z[a]]}" for a in MONEY if a not in ("household_net_income", "child_benefit")) + f" CB={z['child_benefit'][0]:.2f} HNI={z['household_net_income'][0]:.2f}")
    for (name, y), (rows, L) in lim.items():
        nper = 2 if "allowance" not in name else 1
        for v in V:
            z = res[v, f"lim{name[:9].replace(' ', '')}{L}{y}"]["plain"]; c = defaultdict(Counter)
            for n, (band, a) in enumerate(rows):
                i = n * nper
                if name.startswith("charge"): bad = abs(z["CB_HITC"][i] - int(z["child_benefit"][n])) > .5
                elif name.startswith("childcare"): bad = z[MONEY[6]][i] > 0
                else: bad = z["personal_allowance"][i] > 0
                c[band][bool(bad)] += 1
            out.append(f"LIMIT {name} {y} {v:6} " + "; ".join(f"{b}: {q[True]} of {q[True]+q[False]} wrong" for b, q in c.items()))
    cnt = defaultdict(Counter); eg = defaultdict(list)
    for y, hs in tw.items():
        rows = H.situation(y, hs)[1]
        for kind in ("tw", "en"):
            for v in V[1:]:
                g0, g1, w = res["main", f"{kind}{y}"]["plain"], res[v, f"{kind}{y}"]["plain"], right[y]
                for n, (i, j, t, k) in enumerate(rows):
                    for q in TN:
                        if q == "makes_marriage_allowance_election": continue
                        e0, e1 = abs(g0[q][n] - w[q][n]), abs(g1[q][n] - w[q][n]); tol = 1e-6 if q.endswith("rate") else .07
                        cl = "nearer" if e1 < e0 - tol else "FURTHER" if e1 > e0 + tol else "same"
                        cnt[kind, v, q][cl] += 1
                        if e1 > tol: cnt[kind, v, q]["new wrong"] += 1
                        if cl == "FURTHER": eg[kind, v, q].append(f"{y} {hs[i]['region'][:3]} main {g0[q][n]:.4f} new {g1[q][n]:.4f} right {w[q][n]:.4f} | " + ",".join(f"{a}={b/100}" for a, b in (hs[i]["fams"][0]["adults"][k] if t == "a" else {}).items() if isinstance(b, int) and b and a not in ("age", "pence")))
    for key, c in cnt.items(): out.append(f"TWIN {key[0]} {key[1]:6} {key[2]:28} " + " ".join(f"{a}={b}" for a, b in sorted(c.items())))
    for key, e in eg.items(): out += [f"EG {key} {t}"[:330] for t in e[:2]]
    text = "\n".join(out)
    pytest.fail(text)
