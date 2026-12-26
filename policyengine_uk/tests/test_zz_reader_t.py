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
 "H 2022 SCO entered ANI 50270, sav 22309.38 div 121184.30 gift 93223.68": (2022, home(2022, {"a": P(savings_interest_income=22309.38, dividend_income=121184.3, adjusted_net_income=50270, **{G: 93223.68})}, "SCOTLAND")),
 "E1 2022 pay 80000 gift 10000 -> 70000; child 17 with 75000 of dividends": (2022, home(2022, {"a": P(employment_income=80000, **{G: 10000}), "c": dict(age=17, dividend_income=75000, current_education="UPPER_SECONDARY")})),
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
    ent = {}
    for y in (2017, 2019, 2022, 2024, 2026, 2030):
        r = random.Random(y); hs = []; ani = []
        U = {2017: 45_000, 2019: 50_000}.get(y, 50_270) * 100; T = (150_000 if y < 2023 else 125_140) * 100
        for n in range(600):
            L = U if n % 3 < 2 else T; d = r.choice([0, 0, 0, 1, -1, 100])
            g = r.randint(1, r.choice([500_000, 10_000_000])); ga = 4 * r.randint(100, 100_000) if r.random() < .3 else 0
            sav = r.randint(60_000, 1_000_000); tot = L + d + g + ga * 5 // 4 * 0
            a = dict(age=60, pay=0, sav=sav, div=0, pen=tot - sav, prop=0, loss=0, gift=g, ga=ga, emp=0, ras=0, er=0, cg=0, pence=True, target="")
            hs.append(dict(region=r.choice(H.REG), fams=[dict(adults=[a], kids=[], opt=False, married=False)])); ani.append((L + d - ga * 5 / 4) / 100)
        c = [dict(h, fams=[dict(h["fams"][0], adults=[dict(h["fams"][0]["adults"][0], pen=h["fams"][0]["adults"][0]["pen"] - h["fams"][0]["adults"][0]["gift"], gift=0)])]) for h in hs]
        ent[y] = hs
        for v in V:
            job = {"entered": (y, H.situation(y, hs)[0], None, {"adjusted_net_income": ani}, TN), "plain": (y, H.situation(y, hs)[0], None, {}, TN)}
            if v == "main": job["right"] = (y, H.situation(y, c)[0], None, {}, TN)
            jobs.append((v, f"ent{y}", job))
    with ThreadPoolExecutor(4) as pool:
        res = dict(zip([(v, t) for v, t, _ in jobs], pool.map(lambda a: run(*a), jobs)))
    out = []
    for k, (y, s) in CASES.items():
        out.append(f"CASE {k}")
        n = len(s["people"])
        for v in V:
            z = res[v, "cases"][k]
            out.append(f"   {v:6} " + " ".join(f"{a}={[round(float(t), 2) for t in z[a]]}" for a in MONEY if a not in ("household_net_income", "child_benefit")) + f" CB={z['child_benefit'][0]:.2f} HNI={z['household_net_income'][0]:.2f}")
    cnt = defaultdict(Counter); eg = defaultdict(list)
    for y, hs in ent.items():
        w = res["main", f"ent{y}"]["right"]
        for kind in ("entered", "plain"):
            for v in V[1:]:
                g0, g1 = res["main", f"ent{y}"][kind], res[v, f"ent{y}"][kind]
                for n, h in enumerate(hs):
                    a = h["fams"][0]["adults"][0]; after = a["pen"] + a["sav"] - a["gift"]; ga = a["ga"] * 5 / 4
                    taxable = after - 100 * H.pa_law(y, after - ga) - ga
                    U = {2017: 33_500, 2019: 37_500}.get(y, 37_700) * 100; T = (150_000 if y < 2023 else 125_140) * 100
                    law = {"savings_allowance": 0 if taxable > T else 500 if taxable > U else 1000, "personal_allowance": H.pa_law(y, after - ga), "income_tax": w["income_tax"][n] + 0}
                    for q in ("income_tax", "savings_allowance", "personal_allowance"):
                        if q == "income_tax" and w["savings_allowance"][n] != law["savings_allowance"]: continue
                        e0, e1 = abs(g0[q][n] - law[q]), abs(g1[q][n] - law[q])
                        cl = "nearer" if e1 < e0 - .07 else "FURTHER" if e1 > e0 + .07 else "same"
                        cnt[kind, v, q][cl] += 1; cnt[kind, v, q]["new wrong"] += e1 > .07; cnt[kind, v, q]["main wrong"] += e0 > .07
                        if cl == "FURTHER": eg[kind, v, q].append(f"{y} {h['region'][:3]} main {g0[q][n]:.2f} new {g1[q][n]:.2f} right {law[q]:.2f} | " + ",".join(f"{a}={b/100}" for a, b in h["fams"][0]["adults"][0].items() if isinstance(b, int) and b and a not in ("age", "pence")))
    for key, c in cnt.items(): out.append(f"TWIN {key[0]} {key[1]:6} {key[2]:28} " + " ".join(f"{a}={b}" for a, b in sorted(c.items())))
    for key, e in eg.items(): out += [f"EG {key} {t}"[:330] for t in e[:4]]
    text = "\n".join(out)
    pytest.fail(text)
