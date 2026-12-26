"""Throwaway check; not for merging."""
import collections, json, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
import pytest, yaml
HERE = Path(__file__).parent; ROOT = HERE.parents[1]
T = "tax_free_childcare"
def closing(b, lim):
    y = b.year + lim
    d = date(y, 9, 1) if (b.month, b.day) < (9, 1) else date(y + 1, 9, 1)
    while d.weekday() != 5: d += timedelta(1)   # Saturday ends the week
    return d
TAB = [(date(2018, 2, 14), None)]
def opening(b, dis):
    p = yaml.safe_load((ROOT / "policyengine_uk/parameters/gov/hmrc/tax_free_childcare/start_date/by_birth_date.yaml").read_text())
    o = 0
    for br in p["brackets"]:
        t = list(br["threshold"].values())[-1]; a = list(br["amount"].values())[-1]
        t = t["value"] if isinstance(t, dict) else t; a = a["value"] if isinstance(a, dict) else a
        if int(b.strftime("%Y%m%d")) >= int(t): o = int(a)
    o = date(o // 10000, o // 100 % 100, o % 100)
    if dis and closing(b, 16) >= date(2017, 4, 21): o = min(o, date(2017, 4, 21))
    return o
def test_check(tmp_path):
    old = tmp_path / "main"; shutil.copytree(ROOT / "policyengine_uk", old / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"))
    for f in (HERE / "zz_main").rglob("*.txt"): shutil.copy(f, old / "policyengine_uk" / str(f.relative_to(HERE / "zz_main"))[:-4])
    for f in ROOT.glob("*.toml"): shutil.copy(f, old)
    alt = tmp_path / "alt"; shutil.copytree(ROOT / "policyengine_uk", alt / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"))
    for f in (HERE / "zz_alt").rglob("*.txt"): shutil.copy(f, alt / "policyengine_uk" / str(f.relative_to(HERE / "zz_alt"))[:-4])
    for f in ROOT.glob("*.toml"): shutil.copy(f, alt)
    w = tmp_path / "w.py"; shutil.copy(HERE / "zz_worker.txt", w)
    groups = ["2015,2016,2017,2018", "2019,2020,2021,2022", "2023,2024,2025,2026", "2027,2028,2029,2030"]
    def go(j):
        root, tag, i = j; o = tmp_path / f"{tag}{i}.json"
        r = subprocess.run([sys.executable, str(w), str(o), groups[i]], cwd=root, env=dict(os.environ, PYTHONPATH=str(root), OMP_NUM_THREADS="1"), capture_output=True, text=True)
        return tag, i, r.returncode, r.stderr[-700:]
    with ThreadPoolExecutor(4) as ex: done = list(ex.map(go, [(r, t, i) for i in range(4) for r, t in ((old, "a"), (ROOT, "b"), (alt, "c"))]))
    L = [str(x) for x in done if x[2]]
    D = {t: [json.load(open(tmp_path / f"{t}{i}.json")) for i in range(4)] for t in "abc" if not L}
    if L: pytest.fail("\n".join(L), pytrace=False)
    a, b, cc = (D[t][2] for t in "abc")
    for h, n in enumerate(b["names"]):
        t = lambda s: "ERR " + str([v for v in s.values() if isinstance(v, str)])[:200] if any(isinstance(v, str) for v in s.values()) else f"tfc {sum(s[T]):.2f} uc {sum(s['universal_credit']):.0f} grant {sum(s['childcare_grant']):.2f} net {s['household_net_income'][0]:.0f}"
        p, q, r = (t(s["special"][h]) for s in (a, b, cc))
        if n[:2] != "UC" or p != q: L.append(f"{n}: {p} -> {q}" + (f" | alt {r}" if r != q else ""))
    for y in (2019, 2020, 2021): L.append(f"cdp/adp amount entered {y}: {D['a'][1][f'cdp{y}'][T]} -> {D['b'][1][f'cdp{y}'][T]}")
    c = collections.Counter(); down = []; off = []
    for g_ in range(4):
        for key, x in D["a"][g_]["draw"].items():
            z = D["b"][g_]["draw"][key]; y, q = key.split("|"); y = int(y); homes = D["b"][g_]["homes"][str(y)]
            for v in x:
                if v != "idx" and x[v] != z[v]: c[f"q{q} {v}"] += 1 if isinstance(x[v], str) else sum(m != n for m, n in zip(x[v], z[v]))
            bus = sorted({(h, u) for h, u, _ in z["idx"]}); el = dict(zip(bus, z["tax_free_childcare_eligible"])); opened = {}
            c["homes"] += len(homes); kids = []
            for k, (h, u, i) in enumerate(z["idx"]):
                p = homes[h][1][u][1][i]; bu = homes[h][1][u][0]
                paid = any(z[v][k] > 0 for v in ("dla", "pip", "armed_forces_independence_payment", "child_disability_payment", "adult_disability_payment"))
                if p["is_parent"]: continue
                n = p["date_of_birth"]; bd = date(n // 10000, n // 100 % 100, n % 100); dis = paid or p.get("is_blind", False) or p.get("is_disabled_for_benefits", False)
                opened[h] = min(opened.get(h, date(9999, 1, 1)), max(opening(bd, dis), bd)); kids.append((k, h, u, bd, dis, p, bu))
            for k, h, u, bd, dis, p, bu in kids:
                s, e = date(y, 4, 6), date(y + 1, 4, 5); cl = min(e, closing(bd, 16 if dis else 11)); op = s if bd >= opening(bd, dis) else max(s, opened[h])
                share = max(0, (cl - op).days + 1) / ((e - s).days + 1); part = share if q == "0" else min(share, bu["tax_free_childcare_eligible_declaration_periods"] / 4)
                right = el[(h, u)] * part * min(.2 * p["childcare_expenses"], 4000 if dis else 2000); m, n = x[T][k], z[T][k]
                c[f"q{q} off law main"] += abs(m - right) > .02; c[f"q{q} off law new"] += abs(n - right) > .02
                if abs(n - right) > .02: off.append(f"OFF {y} q{q} b.{bd} {dis} {m}->{n} law {right:.2f}")
                if n < m: off.append(f"TFCDOWN {y} q{q} {bd} {m}->{n}")
            for h in range(len(homes)):
                m, n = x["household_net_income"][h], z["household_net_income"][h]
                if n < m - .01:
                    c[f"q{q} HOMES WORSE OFF"] += 1; w_ = lambda s, v: round(sum(t for t, i in zip(s[v], bus) if i[0] == h)); r_ = lambda s, v: round(sum(t for t, i in zip(s[v], z["idx"]) if i[0] == h))
                    down.append(f"DOWN {y} q{q} h{h} {homes[h][0]['region']} net {m:.0f}->{n:.0f} tfc {r_(x, T)}->{r_(z, T)} uc {w_(x, 'universal_credit')}->{w_(z, 'universal_credit')} grant {r_(x, 'childcare_grant')}->{r_(z, 'childcare_grant')} hb {w_(x, 'housing_benefit')}->{w_(z, 'housing_benefit')} per {[u[0]['tax_free_childcare_eligible_declaration_periods'] for u in homes[h][1]]}")
                elif n > m + .01: c[f"q{q} homes better off"] += 1
    alt_ = collections.Counter()
    for g_ in range(4):
        for key, x in D["a"][g_]["draw"].items():
            z, r = D["b"][g_]["draw"][key], D["c"][g_]["draw"][key]; q = key[-2:]
            for m, n, o in zip(x["household_net_income"], z["household_net_income"], r["household_net_income"]):
                alt_[f"{q} new worse than main"] += n < m - .01; alt_[f"{q} alt worse than main"] += o < m - .01; alt_[f"{q} alt differs from new"] += abs(o - n) > .01; alt_[f"{q} alt below new"] += o < n - .01
            alt_[f"{q} errors"] += sum(isinstance(v, str) for v in r.values())
    L.append(str(dict(alt_))); s_ = str(dict(sorted(c.items()))); L += [s_[i:i + 350] for i in range(0, len(s_), 350)]; L += off[:6]
    L += [d for d in down if " q0 " in d][:10] + [d for d in down if " q1 " in d][:8]
    pytest.fail("\n".join(x[:380] for x in L), pytrace=False)
