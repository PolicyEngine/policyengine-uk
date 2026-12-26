import math, os, pickle, random, shutil, subprocess, sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pytest
HERE = Path(__file__).parent / "zz_l2"
V = ["main", "before", "branch"]
G = "charitable_investment_gifts"
CPS = "gov.contrib.cps.marriage_tax_reforms."
HITC = {"gov.contrib.conservatives.cb_hitc_household": {"2015-01-01.2030-12-31": True}}
MONEY = ["adjusted_net_income", "personal_allowance", "unused_personal_allowance", "savings_allowance", "CB_HITC", "is_higher_earner", "income_tax", "tax_free_childcare_meets_income_requirements", "tax_free_childcare", "extended_childcare_entitlement", "child_benefit", "household_net_income"]
def home(y, people, region="LONDON", **fam):
    m = list(people)
    fam = {"would_claim_child_benefit": True, **fam}
    return dict(people={k: {a: {y: b} for a, b in v.items()} for k, v in people.items()}, benunits={"f": dict(members=m, **{a: {y: b} for a, b in fam.items()})}, households={"h": dict(members=m, region={y: region})})
P = lambda age=40, **k: dict(age=age, **k)
def gap(y, a, b, g, who="b", fam={}, **kw):
    x, z = P(50, employment_income=a), P(29, employment_income=b)
    (z if who == "b" else x)[G] = g
    for k, v in kw.items(): x[k] = z[k] = v
    kid = P(5)
    if "is_claimant_or_partner" in kw or "is_parent" in kw: kid.update({k: False for k in kw})
    return (y, home(y, {"a": x, "b": z, "c": kid}, **fam), None)
CASES = {
 "D1 2026 ages 50 on 20,000 and 29 on 90,000 who gives 1,000, no flags": gap(2026, 20000, 90000, 1000),
 "D2 same, is_married": gap(2026, 20000, 90000, 1000, fam={"is_married": True}),
 "D3 same, is_couple": gap(2026, 20000, 90000, 1000, fam={"is_couple": True}),
 "D4 same, both is_parent": gap(2026, 20000, 90000, 1000, is_parent=True),
 "D5 same, both claimant_or_partner": gap(2026, 20000, 90000, 1000, is_claimant_or_partner=True),
 "D6 the elder gives 100": gap(2026, 20000, 90000, 100, who="a"),
 "D7 2022 23 years apart, 30,000 and 75,000 gives 50": gap(2022, 30000, 75000, 50, fam={"is_married": True}),
 "D8 elder 70,000 younger 90,000 gives 1,000": gap(2026, 70000, 90000, 1000, fam={"is_married": True}),
 "P1a childcare 140,409.71 less 40,409.70": (2026, home(2026, {"a": P(employment_income=140409.71, **{G: 40409.70}), "b": P(38, employment_income=30000), "c": P(2, childcare_expenses=8000)}), None),
 "P1b 2018 pension 96,227.62 less 36,227.62": (2018, home(2018, {"a": P(65, private_pension_income=96227.62, **{G: 36227.62}), "c": P(8)}), None),
 "P1c 131,624.77 less 6,484.77": (2026, home(2026, {"a": P(employment_income=131624.77, **{G: 6484.77})}), None),
 "P2 2022 SCO entered 50,270": (2022, home(2022, {"a": P(savings_interest_income=22309.38, dividend_income=121184.3, adjusted_net_income=50270, **{G: 93223.68})}, "SCOTLAND"), None),
 "P3 entered 0, pay 12,000 gift 12,000": (2026, home(2026, {"a": P(employment_income=12000, adjusted_net_income=0, **{G: 12000})}), None),
 "P4 2022 parent 80,000 gives 10,000, child 17 75,000": (2022, home(2022, {"a": P(employment_income=80000, **{G: 10000}), "c": P(17, dividend_income=75000, current_education="UPPER_SECONDARY")}), None),
 "P4h same, household charge reform": (2022, home(2022, {"a": P(employment_income=80000, **{G: 10000}), "c": P(17, dividend_income=75000, current_education="UPPER_SECONDARY")}), HITC),
 "X1 example ENG 110,000 gives 10,000": (2026, home(2026, {"a": P(employment_income=110000, **{G: 10000})}), None),
 "X2 example SCO": (2026, home(2026, {"a": P(employment_income=110000, **{G: 10000})}, "SCOTLAND"), None),
 "X3 ENG 125,140 gives 25,140": (2026, home(2026, {"a": P(employment_income=125140, **{G: 25140})}), None),
 "X4 SCO 125,140 gives 25,140": (2026, home(2026, {"a": P(employment_income=125140, **{G: 25140})}, "SCOTLAND"), None),
 "X5 2022 18,653.20 int 105,801.48 div gift 74,184.67 SCO": (2022, home(2022, {"a": P(savings_interest_income=18653.20, dividend_income=105801.48, **{G: 74184.67})}, "SCOTLAND"), None),
 "X6 2015 div 90,000 gift 10,000": (2015, home(2015, {"a": P(dividend_income=90000, **{G: 10000})}), None),
 "X7 2015 SCO pay 50,000": (2015, home(2015, {"a": P(employment_income=50000)}, "SCOTLAND"), None),
 "X8 40,300 9,000 1,570 gift 100, spouse none": (2026, home(2026, {"a": P(employment_income=40300, savings_interest_income=9000, dividend_income=1570, would_claim_marriage_allowance=True, **{G: 100}), "b": P(would_claim_marriage_allowance=True)}, is_married=True), None),
 "X9 pay 280,000 gift 30,000": (2026, home(2026, {"a": P(employment_income=280000, **{G: 30000})}), None),
 "X10 5,000 gives 60,000 entered 0 plan 5": (2026, home(2026, {"a": P(employment_income=5000, adjusted_net_income=0, student_loan_plan="PLAN_5", **{G: 60000})}), None),
 "A1 pay 240,000.05 gift 140,000.04": (2026, home(2026, {"a": P(employment_income=240000.05, **{G: 140000.04}), "b": P(38, employment_income=30000), "c": P(2, childcare_expenses=8000)}), None),
 "B1 pay 300,000.01 gift 200,000": (2026, home(2026, {"a": P(employment_income=300000.01, **{G: 200000}), "b": P(38, employment_income=30000), "c": P(2, childcare_expenses=8000)}), None),
}
def pa_law(y, ani):
    amt = {2015: 10600, 2016: 11000, 2017: 11500, 2018: 11850, 2019: 12500, 2020: 12500}.get(y, 12570)
    return max(0, amt - max(0, ani - 10_000_000) // 200)
def pct(y, ani):
    lo, w = (5_000_000, 10000) if y < 2024 else (6_000_000, 20000)
    return min(100, max(0, (ani - lo) // w))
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
def test_wide(tmp_path):
    build(tmp_path); jobs = [(v, "cases", {k: (y, s, r, {}, MONEY + ["pension_annual_allowance", "student_loan_repayment", "net_income"]) for k, (y, s, r) in CASES.items()}) for v in V]
    # part 2: people at each exact limit, a penny either side
    sets = {}
    for y, limits in {2018: [50000, 60000, 100000], 2022: [50000, 60000, 100000, 125140], 2023: [50000, 60000, 100000, 125140], 2024: [60000, 80000, 100000, 125140], 2026: [60000, 80000, 100000, 125140], 2030: [60000, 80000, 100000]}.items():
        r = random.Random(77 + y)
        for form in ("one", "two", "mix", "big"):
            rows, truth = [], []
            for L in limits:
                for _ in range(300 if form in ("one", "two") else 150):
                    g = r.randint(500_000, 10_000_000) if form != "big" else r.randint(10_000_000, 40_000_000)
                    for d in (-1, 0, 1):
                        tot = L * 100 + d; a = {"age": 66, G: g}
                        if form in ("one", "big"): a["private_pension_income"] = tot + g
                        elif form == "two":
                            x = r.randint(1, tot + g - 1); a["private_pension_income"] = x; a["dividend_income"] = tot + g - x
                        else:
                            ga = 4 * r.randint(1, 250_000); ras = r.randint(1, 360_000)
                            tt = tot + g + ga * 5 // 4 + ras; s = r.randint(1, 3_000_000); dv = r.randint(1, 3_000_000)
                            a.update(gift_aid=ga, personal_pension_contributions=ras, savings_interest_income=s, dividend_income=dv, private_pension_income=tt - s - dv)
                        rows.append(a); truth.append((L, d, tot))
            sets[y, form] = (rows, truth)
            for v in V: jobs.append((v, f"lim{y}{form}", {"x": (y, singles(y, rows, REG), None, {}, ["adjusted_net_income", "personal_allowance", "CB_HITC", "income_tax", "is_higher_earner"])}))
    # part C: savings allowance, income before the gift just over 100,000, after it a penny round the 50,270 limit
    psa = {}
    for y in (2021, 2022, 2024, 2026):
        r = random.Random(5 + y); rows = []
        for n in range(1500):
            tot = 5_027_000 + r.choice([1, 1, 1, 0, -1, 2]); pre = 10_000_000 + r.randint(1, 30_000)
            s = r.randint(150_000, 3_000_000); form = n % 3
            a = {"age": 66, G: pre - tot, "savings_interest_income": s}
            if form == 0: a["private_pension_income"] = pre - s
            elif form == 1: a["dividend_income"] = pre - s
            else:
                dv = r.randint(1, 3_000_000); a["dividend_income"] = dv; a["private_pension_income"] = pre - s - dv
            rows.append(a)
        psa[y] = rows
        for v in V: jobs.append((v, f"psa{y}", {"x": (y, singles(y, rows, REG), None, {}, ["adjusted_net_income", "personal_allowance", "income_tax", "savings_allowance"])}))
    res = runall(tmp_path, jobs); out = []
    for k in CASES:
        out.append("CASE " + k)
        for v in V:
            z = res[v, "cases"][k]
            if isinstance(z, str): out.append(f"  {v} {z}"); continue
            out.append(f"  {v:6} " + " ".join(f"{a[:22]}={[round(float(t), 2) for t in z[a]]}" for a in z if a not in ("unused_personal_allowance",) or k[:2] == "P3"))
    for (y, form), (rows, truth) in sets.items():
        for v in V:
            z = res[v, f"lim{y}{form}"]["x"]; c = Counter(); w = []; m = res["main", f"lim{y}{form}"]["x"]
            for i, (L, d, tot) in enumerate(truth):
                j = 2 * i; cb = pct(y, tot) * 10; pa = pa_law(y, tot); inc = tot <= 10_000_000
                bad = [abs(z["CB_HITC"][j] - cb) > .01, abs(z["personal_allowance"][j] - pa) > .01, (z["adjusted_net_income"][j] <= 100000) != inc]
                bm = [abs(m["CB_HITC"][j] - cb) > .01, abs(m["personal_allowance"][j] - pa) > .01, (m["adjusted_net_income"][j] <= 100000) != inc]
                for q, b, b0 in zip(("charge", "pa", "childcare"), bad, bm):
                    if b: c[f"{q}@{L}{d:+}"] += 1
                    if b and not b0 and v != "main":
                        c["FURTHER " + q] += 1
                        if len(w) < 3 and v == "branch": w.append(f"{q} {rows[i]} ani {z['adjusted_net_income'][j]:.4f} should {tot/100}")
            if v == "main": c = Counter({q: n for q, n in c.items() if "+0" in q or True}); out.append(f"LIM {y} {form} main wrong total {sum(c.values())}")
            else: out.append(f"LIM {y} {form} {v} " + str(dict(c))); out += ["    " + t for t in w]
    for y, rows in psa.items():
        for v in V[1:]:
            z, m = res[v, f"psa{y}"]["x"], res["main", f"psa{y}"]["x"]; c = Counter(); w = []
            for i, a in enumerate(rows):
                j = 2 * i; tot = sum(b for k, b in a.items() if k not in ("age", G)) - a[G]
                right = 1000 if tot <= 5_027_000 else 500
                e0, e1 = m["savings_allowance"][j] != right, z["savings_allowance"][j] != right
                c["main wrong"] += e0; c["here wrong"] += e1; c["here wrong, main right"] += e1 and not e0
                if e1 and not e0 and len(w) < 6: w.append(f"{REG[i % 4]} {a} tax main {m['income_tax'][j]:.2f} here {z['income_tax'][j]:.2f} pa main {m['personal_allowance'][j]} ani {z['adjusted_net_income'][j]:.4f}")
            out.append(f"PSA {y} {v} {dict(c)}"); out += ["    " + t for t in w]
    lines = []
    for t in out:
        if t.startswith("  ") and lines: lines[-1] += " || " + t.strip()
        else: lines.append(t)
    pytest.fail("\n".join(lines))
