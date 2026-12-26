import math, os, pickle, shutil, subprocess, sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pytest
HERE = Path(__file__).parent / "zz_reader_t"
sys.path.insert(0, str(HERE))
import homes as H
N = 170
NAMES = ["adjusted_net_income", "personal_allowance", "CB_HITC", "child_benefit", "child_benefit_entitlement", "income_tax", "personal_pension_contributions_tax", "pension_annual_allowance", "tax_free_childcare_meets_income_requirements", "extended_childcare_entitlement_meets_income_requirements", "student_loan_repayment", "capital_gains_tax", "unused_personal_allowance", "taxable_employment_income"]
CPS = "gov.contrib.cps.marriage_tax_reforms."; SPAN = "2015-01-01.2030-12-31"
REFORMS = {"ma": None, "cps": {CPS + "marriage_neutral_it.neutralise_income_tax": {SPAN: True}, CPS + "marriage_neutral_it.max_child_age": {SPAN: 5}}, "full": {CPS + "expanded_ma.ma_rate": {SPAN: 1}, CPS + "expanded_ma.remove_income_condition": {SPAN: True}, CPS + "expanded_ma.max_child_age": {SPAN: 5}}, "hitc": {"gov.contrib.conservatives.cb_hitc_household": {SPAN: True}}, "taper70": {"gov.hmrc.income_tax.allowances.personal_allowance.maximum_ANI": {SPAN: 70000}}}
TN = ["income_tax", "CB_HITC", "adjusted_net_income", "personal_allowance", "makes_marriage_allowance_election", "child_benefit"]
def test_wide(tmp_path):
    root = Path(__file__).parents[2]
    variants = ["main", "branch"] + (["fix"] if any((HERE / "fix").rglob("*.py")) else [])
    for v in variants:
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
    years = list(range(2015, 2031)); data = {}; jobs = []
    for y in years:
        hs = H.draw(y, N, 7) + H.draw_limits(y, 130, 9); sit, rows = H.situation(y, hs); data[y] = (hs, rows)
        pa, ani = [], []
        for i, j, t, k in rows:
            f = hs[i]["fams"][j]
            x = H.law(y, f["adults"][k])[0] if t == "a" else f["kids"][k]["div"]
            ani.append(x / 100); pa.append(H.pa_law(y, x))
        for v in variants:
            job = {"plain": (y, sit, None, {}, NAMES), "entered": (y, sit, None, {"adjusted_net_income": ani}, NAMES)}
            if v == "main": job["right"] = (y, sit, None, {"personal_allowance": pa}, NAMES)
            jobs.append((v, y, job))
    tw = {}
    for name, ref in REFORMS.items():
        for y in ([2016, 2019, 2022, 2024, 2026, 2028] if name == "ma" else [2023, 2026] if name in ("hitc", "taper70") else [2025, 2026]):
            r = H.random.Random(len(name) * 1000 + y); hs = [H.twin_couple(r, y, name) for _ in range(150)]
            tw[name, y] = hs
            for v in variants:
                job = {"plain": (y, H.situation(y, hs, True)[0], ref, {}, TN)}
                if v == "main": job["right"] = (y, H.situation(y, H.without_gift(hs), True)[0], ref, {}, TN)
                jobs.append((v, name + str(y), job))
    with ThreadPoolExecutor(4) as ex:
        res = dict(zip([(v, y) for v, y, _ in jobs], ex.map(lambda a: run(a[0], a[1], a[2]), jobs)))
    count = defaultdict(Counter); ex_ = defaultdict(list); tags = defaultdict(Counter)
    for y in years:
        hs, rows = data[y]; right = res["main", y]["right"]
        fam = defaultdict(list)
        for n, (i, j, t, k) in enumerate(rows): fam[i, j].append((n, t, k))
        for (i, j), mem in fam.items():
            f = hs[i]["fams"][j]; A = {n: dict(f["adults"][k]) for n, t, k in mem if t == "a"}
            for n, a in A.items():
                if y >= 2029 and a["pay"]: a["pay"] = round(100 * float(right["taxable_employment_income"][n])); a["cut"] = 1
            L = {n: H.law(y, a) for n, a in A.items()}
            top = max(x[0] for x in L.values()); payers = [n for n in A if L[n][0] == top]
            ent = right["child_benefit_entitlement"]
            b = res["main", y]["plain"]["child_benefit_entitlement"]; cb = round(float(b[len({(r[0], r[1]) for r in rows[:mem[0][0]]})]), 2)
            allani = [L[n][0] if t == "a" else f["kids"][k]["div"] for n, t, k in mem]
            if f["opt"] and H.charge_pct(y, max(allani), True) >= 100: cb = 0.0
            ch = math.floor(math.floor(cb + 1e-6) * H.charge_pct(y, top) / 100 + 1e-9)
            for sc in ("plain", "entered"):
                fr = {}
                for n, t, k in mem:
                    a = A.get(n); r = {}
                    if a:
                        r["ani"] = L[n][0] / 100; r["pa"] = H.pa_law(y, L[n][0])
                        if len(payers) == 1: r["charge"] = ch if n == payers[0] else 0
                        r["aa"] = H.aa_law(y, a, L[n][1])
                        if a["pay"] > 2_500_000: r["tfc"] = r["ext"] = float(L[n][0] <= 100_000_00)
                    else:
                        r["charge"] = 0; r["pa"] = H.pa_law(y, f["kids"][k]["div"])
                    r["tax"] = right["income_tax"][n] - right["CB_HITC"][n] - right["personal_pension_contributions_tax"][n]
                    r["sl"] = right["student_loan_repayment"][n]; r["cgt"] = right["capital_gains_tax"][n]
                    r["unused"] = None if not a else max(0, H.pa_law(y, L[n][0]) - L[n][1] / 100)
                    fr[n] = r
                def got(v, n):
                    q = res[v, y][sc]
                    return dict(ani=q["adjusted_net_income"][n], pa=q["personal_allowance"][n], charge=q["CB_HITC"][n], aa=q["pension_annual_allowance"][n], tfc=q["tax_free_childcare_meets_income_requirements"][n], ext=q["extended_childcare_entitlement_meets_income_requirements"][n], tax=q["income_tax"][n] - q["CB_HITC"][n] - q["personal_pension_contributions_tax"][n], sl=q["student_loan_repayment"][n], cgt=q["capital_gains_tax"][n], unused=q["unused_personal_allowance"][n])
                kid = any(t == "c" and f["kids"][k]["div"] for n, t, k in mem)
                for v in variants[1:]:
                    famch = [0, 0, 0]
                    for n, t, k in mem:
                        g0, g1 = got("main", n), got(v, n)
                        for name, want in fr[n].items():
                            if want is None: continue
                            e0, e1 = abs(g0[name] - want), abs(g1[name] - want)
                            tol = .07 if name in ("ani", "tax", "unused", "sl", "cgt") else .02
                            w = "nearer" if e1 < e0 - tol else "FURTHER" if e1 > e0 + tol else "same" if abs(g0[name]-g1[name]) <= tol else "same distance"
                            if e1 > tol: count[sc, v, name]["branch wrong"] += 1
                            count[sc, v, name][w] += 1
                            if w == "FURTHER":
                                a = A.get(n) or {"kid": f["kids"][k]}
                                tags[sc, v, name][("kid income " if kid else "") + ("cut " * bool(a.get("cut")) + ("pence" if a.get("pence") else "whole"))] += 1
                                ex_[sc, v, name].append((kid, f"{y} {hs[i]['region'][:3]} main {g0[name]:.2f} new {g1[name]:.2f} right {want:.2f} | " + ",".join(f"{x}={z/100 if isinstance(z,int) and x not in ('age','pence') else z}" for x, z in a.items() if z) + " | others " + str([round(L[m][0]/100, 2) for m in A if m != n]) + (f" kid {[c['div']/100 for c in f['kids'] if c['div']]}" if kid else "")))
    for (name, y), hs in tw.items():
        g0, w = res["main", name + str(y)]["plain"], res["main", name + str(y)]["right"]
        rows = H.situation(y, hs)[1]; groups = defaultdict(list)
        for n, x in enumerate(rows): groups[x[0]].append(n)
        for v in variants[1:]:
            g1 = res[v, name + str(y)]["plain"]
            for h, ns in groups.items():
                for var in ("income_tax", "CB_HITC", "adjusted_net_income", "personal_allowance", "home tax"):
                    for m in ([ns] if var == "home tax" else [[n] for n in ns]):
                        q = "income_tax" if var == "home tax" else var
                        want, a0, a1 = (sum(z[q][n] for n in m) for z in (w, g0, g1)); e0, e1 = abs(a0 - want), abs(a1 - want)
                        c = "nearer" if e1 < e0 - .07 else "FURTHER" if e1 > e0 + .07 else "same"
                        k = ("twin " + name, v, var); count[k][c] += 1
                        if e1 > .07: count[k]["branch wrong"] += 1
                        if c == "FURTHER": ex_[k].append((False, f"{y} {hs[h]['region'][:3]} main {a0:.2f} new {a1:.2f} right {want:.2f} kids {len(hs[h]['fams'][0]['kids'])} | " + " ; ".join(",".join(f"{x}={z/100}" for x, z in a.items() if z and x not in ("age", "pence", "target")) for a in hs[h]["fams"][0]["adults"]) + f" elects {[int(z['makes_marriage_allowance_election'][n]) for z in (w, g0, g1) for n in ns[:2]]}"))
    lines = []
    for key in count:
        c = count[key]
        if not c["FURTHER"] and key[2] not in ("charge", "income_tax", "home tax", "tax"): continue
        lines.append(f"{key[0]:8}{key[1]:7}{key[2]:7} " + " ".join(f"{a}={b}" for a, b in sorted(c.items())) + (" tags " + str(dict(tags[key])) if tags[key] else ""))
    for key, e in ex_.items():
        lines += [f"EX {key[0]} {key[1]} {key[2]}: {t}"[:420] for _, t in dict.fromkeys([z for z in e if not z[0] and 'cut=' not in z[1]][:3] + [z for z in e if z[0]][:1])]
    pytest.fail("\n".join(lines[:88]))
