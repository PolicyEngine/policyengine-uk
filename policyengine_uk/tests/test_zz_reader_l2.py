import math, os, pickle, random, shutil, subprocess, sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pytest
HERE = Path(__file__).parent / "zz_l2"
V = ["main", "branch", "fix"]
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
 "D9 2022 parent 55 on 80,000 gives 10,000, son 22 with 75,000 in the same family, child 9": (2022, home(2022, {"a": P(55, employment_income=80000, **{G: 10000}), "s": P(22, employment_income=75000), "c": P(9)}), None),
 "D1 2026 ages 50 on 20,000 and 29 on 90,000 who gives 1,000, no flags": gap(2026, 20000, 90000, 1000),
 "D2 same, is_married": gap(2026, 20000, 90000, 1000, fam={"is_married": True}),
 "D3 same, is_couple": gap(2026, 20000, 90000, 1000, fam={"is_couple": True}),
 "D4 same, both is_parent": gap(2026, 20000, 90000, 1000, is_parent=True),
 "D5 same, both claimant_or_partner": gap(2026, 20000, 90000, 1000, is_claimant_or_partner=True),
 "D6 the elder gives 100": gap(2026, 20000, 90000, 100, who="a"),
 "D7 2022 23 years apart, 30,000 and 75,000 gives 50": gap(2022, 30000, 75000, 50, fam={"is_married": True}),
 "D8 elder 70,000 younger 90,000 gives 1,000": gap(2026, 70000, 90000, 1000, fam={"is_married": True}),
 "D10 2026 40 on 90,000 gives 1,000, 38 on 90,000 entered as the higher earner": (2026, home(2026, {"a": P(40, employment_income=90000, is_higher_earner=False, **{G: 1000}), "b": P(38, employment_income=70000, is_higher_earner=True), "c": P(5, is_higher_earner=False)}), None),
 "D11 2026 elder 100,000 gives 30,000, younger 75,000, ages 50 and 29": gap(2026, 100000, 75000, 30000, who="a"),
 "D12 2026 parent 70,000 gives 1,000, child 17 with 120,000": (2026, home(2026, {"a": P(employment_income=70000, **{G: 1000}), "c": P(17, dividend_income=120000, current_education="UPPER_SECONDARY")}), None),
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
Q = ["adjusted_net_income", "personal_allowance", "income_tax", "savings_allowance", "marriage_allowance", "CB_HITC"]
def couples(y, rows, reg):
    pe, bu, ho = {}, {}, {}
    for i, a in enumerate(rows):
        n = f"p{i}"; ma = i % 2 == 0
        pe[n] = {"age": {y: 60}, "would_claim_marriage_allowance": {y: ma}, **{k: {y: v / 100} for k, v in a.items()}}
        pe[n + "s"] = {"age": {y: 60}, "would_claim_marriage_allowance": {y: ma}}
        bu["b" + n] = {"members": [n, n + "s"], "is_married": {y: True}}; ho["h" + n] = {"members": [n, n + "s"], "region": {y: reg[i % len(reg)]}}
    return dict(people=pe, benunits=bu, households=ho)
def test_wide(tmp_path):
    build(tmp_path); jobs = [(v, "cases", {k: (y, s, r, {}, MONEY) for k, (y, s, r) in CASES.items() if k[0] in "DPAB" or k[:2] == "X5"}) for v in V]
    psa, big = {}, {}
    LIMITS = {2017: 4_500_000, 2019: 5_000_000, 2021: 5_027_000, 2022: 5_027_000, 2024: 5_027_000, 2026: 5_027_000, 2028: 5_027_000}
    for y, L in LIMITS.items():
        r = random.Random(50 + y); rows, tw = [], []
        for n in range(1200):
            tot = L + r.choice([1, 1, 1, 0, -1, 2]); pre = 10_000_000 + r.randint(1, 30_000); s = r.randint(150_000, 1_500_000); g = pre - tot
            a = {G: g, "savings_interest_income": s}; k = "private_pension_income" if n % 3 else "dividend_income"; a[k] = pre - s
            if n % 3 == 2: dv = r.randint(1, 1_000_000); a["dividend_income"] = dv; a[k] = pre - s - dv
            rows.append(a); tw.append({**a, G: 0, k: a[k] - g})
        psa[y] = (rows, L)
        for v in V: jobs.append((v, f"psa{y}", {"x": (y, couples(y, rows, REG), None, {}, Q), **({"right": (y, couples(y, tw, REG), None, {}, Q)} if v == "main" else {})}))
    for y, limits in {2018: [50000, 60000, 100000], 2022: [50000, 60000, 100000, 125140], 2026: [60000, 80000, 100000, 125140]}.items():
        r = random.Random(177 + y)
        for form in ("gift 5,000-100,000", "gift 131,072-262,144", "gift 5,000-400,000, income over 262,144", "whole pounds, income over 262,144"):
            rows, truth = [], []
            for lim in limits:
                for _ in range(200):
                    for d in (-1, 0, 1):
                        tot = lim * 100 + d
                        if form[:6] == "whole ": g = r.randint(262_144 - lim, 400_000) * 100; tot = lim * 100 + 100 * d
                        elif "over" in form: g = r.randint(26_214_400 - tot, 40_000_000)
                        elif "131" in form: g = r.randint(13_107_200, 26_214_400)
                        else: g = r.randint(500_000, 10_000_000)
                        a = {"age": 66, G: g, "private_pension_income": tot + g}
                        if r.random() < .3 and "5,000-100" in form: ga = 4 * r.randint(1, 250_000); a["gift_aid"] = ga; a["private_pension_income"] += ga * 5 // 4
                        rows.append(a); truth.append((lim, d, tot))
            big[y, form] = (rows, truth)
            for v in V: jobs.append((v, f"big{y}{form[:12]}{len(form)}", {"x": (y, singles(y, rows, REG), None, {}, ["adjusted_net_income", "personal_allowance", "CB_HITC", "income_tax"])}))
    res = runall(tmp_path, jobs); out = []
    for k in [k for k in CASES if k[0] in "DPAB" or k[:2] == "X5"]:
        for v in V:
            z = res[v, "cases"][k]; z = z if isinstance(z, dict) else {"ERR": [0], "e": z}
            out.append((f"CASE {k} " if v == "main" else "  ") + f"{v}: " + (" ".join(f"{a}={[round(float(t), 2) for t in z[a]]}" for a in ("adjusted_net_income", "CB_HITC", "income_tax", "savings_allowance", "tax_free_childcare", "extended_childcare_entitlement", "household_net_income")) if "ERR" not in z else str(z)))
    for y, (rows, L) in psa.items():
        w, m = res["main", f"psa{y}"]["right"], res["main", f"psa{y}"]["x"]
        for v in V[1:]:
            z = res[v, f"psa{y}"]["x"]; c = Counter(); eg = []
            for i, a in enumerate(rows):
                j = 2 * i; tot = a["savings_interest_income"] + a.get("dividend_income", 0) + a.get("private_pension_income", 0) - a[G]
                c["hand allowance differs from the same home without the gift"] += int(w["savings_allowance"][j] != (1000 if tot <= L else 500))
                e0, e1 = abs(m["income_tax"][j] - w["income_tax"][j]), abs(z["income_tax"][j] - w["income_tax"][j])
                for q in Q[1:]: c["wrong " + q] += int(abs(z[q][j] - w[q][j]) > .07)
                if e1 > e0 + .07:
                    c["TAX FURTHER"] += 1
                    if len(eg) < 6: eg.append(f"{REG[i % 4]} ma {i % 2 == 0} {a} tax main {m['income_tax'][j]:.2f} {v} {z['income_tax'][j]:.2f} right {w['income_tax'][j]:.2f} psa {m['savings_allowance'][j]} {z['savings_allowance'][j]} {w['savings_allowance'][j]} MA {m['marriage_allowance'][j]} {z['marriage_allowance'][j]} {w['marriage_allowance'][j]}")
                elif e1 < e0 - .07: c["tax nearer"] += 1
            out.append(f"PSA {y} {v} {dict(c)}"); out += ["  " + t for t in eg]
    for (y, form), (rows, truth) in big.items():
        tag = f"big{y}{form[:12]}{len(form)}"; m = res["main", tag]["x"]
        for v in V[1:]:
            z = res[v, tag]["x"]; c = Counter(); eg = []
            for i, (lim, d, tot) in enumerate(truth):
                j = 2 * i; cb = pct(y, tot) * 10; pa = pa_law(y, tot); inc = tot <= 10_000_000
                f = lambda x: [abs(x["CB_HITC"][j] - cb) > .01, abs(x["personal_allowance"][j] - pa) > .01, (x["adjusted_net_income"][j] <= 100000) != inc]
                for q, b, b0 in zip(("charge", "pa", "childcare"), f(z), f(m)):
                    if b: c[f"{q}@{lim}{d:+}"] += 1
                    if b and not b0:
                        c["FURTHER " + q] += 1
                        if len(eg) < 2: eg.append(f"{q} {rows[i]} ani {z['adjusted_net_income'][j]:.4f} should {tot/100}")
            out.append(f"BIG {y} {form} {v} {dict(c)}"); out += ["  " + t for t in eg]
    lines = []
    for t in out:
        if t.startswith("  ") and lines: lines[-1] += " || " + t.strip()
        else: lines.append(t)
    pytest.fail("\n".join(lines))
