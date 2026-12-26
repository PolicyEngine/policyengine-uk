"""Throwaway comparison of the repair with main; not for the pull request."""
import collections, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
import numpy as np
import pytest
YEARS = range(2015, 2031)
HERE = Path(__file__).parent
ROOT = HERE.parents[1]
TFC = "tax_free_childcare"

def test_compare(tmp_path):
    from policyengine_uk.tests.test_tax_free_childcare_dates import open_days, opening_day
    old = tmp_path / "main"; shutil.copytree(ROOT / "policyengine_uk", old / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"))
    for f in (HERE / "zz_main").rglob("*.txt"):
        shutil.copy(f, old / "policyengine_uk" / str(f.relative_to(HERE / "zz_main"))[:-4])
    for f in ROOT.glob("*.toml"): shutil.copy(f, old)
    worker = tmp_path / "w.py"; shutil.copy(HERE / "zz_worker.txt", worker)
    def go(job):
        root, tag, y = job; o = tmp_path / f"{tag}{y}.npz"
        r = subprocess.run([sys.executable, str(worker), str(y), str(o)], cwd=root, env=dict(os.environ, PYTHONPATH=str(root), OMP_NUM_THREADS="1"), capture_output=True, text=True)
        return y, tag, r.returncode, r.stdout.strip()[-120:], r.stderr[-500:]
    with ThreadPoolExecutor(4) as ex: done = list(ex.map(go, [(root, tag, y) for y in YEARS for root, tag in ((old, "a"), (ROOT, "b"))]))
    L = [f"{y}{tag} rc{rc} {o} {e}" for y, tag, rc, o, e in done if rc]
    L.append(f"packages: {sorted({o for *_, o, _ in done})}")
    moved = collections.defaultdict(lambda: [0, 0.0, 0.0, set()]); who = collections.defaultdict(collections.Counter); law = collections.defaultdict(lambda: [0, 0, 0, 0, 0.0, 0.0]); ex_ = []; fails = set()
    homes = nkids = compared = 0; uc = []; odd = []; hm = collections.defaultdict(set)
    for y in YEARS:
        try: a, b = (np.load(tmp_path / f"{t}{y}.npz") for t in "ab")
        except Exception as e: L.append(f"{y} {e}"); continue
        homes += int(b["homes"]); nkids += int(b["kids"].sum()); fails |= {("main", x) for x in a["failed"]} | {("new", x) for x in b["failed"]}
        N = len(b["kids"]); unit, home = b["unit"], b["home"]
        for k in b.files:
            if "|" not in k: continue
            sc, v = k.split("|"); compared += sc == "none"; x, z = a[k], b[k]
            d = ~((x == z) | (np.isnan(x) & np.isnan(z))) if x.dtype.kind == "f" else x != z
            if d.any():
                m = moved[(sc, v)]; m[0] += int(d.sum()); m[3].add(y)
                if x.dtype.kind in "fi": q = z.astype(float) - x; m[1] = min(m[1], float(q.min())); m[2] = max(m[2], float(q.max()))
                if sc == "none" and len(d) == b["homes"]:
                    for i in np.flatnonzero(d): hm[y].add(int(i))
        disabled = b["paid"] | b["is_disabled_for_benefits"] | b["is_blind"]
        born = [date(d // 10000, d // 100 % 100, d % 100) for d in b["born"].tolist()]
        opened = {}
        for i in range(N): opened[home[i]] = min(opened.get(home[i], date(9999, 1, 1)), max(opening_day(born[i], disabled[i]), born[i]))
        diy = (date(y + 1, 4, 6) - date(y, 4, 6)).days
        for sc in ("none", "periods"):
            x, z = a[f"{sc}|{TFC}"], b[f"{sc}|{TFC}"]
            for i in range(N):
                e = bool(b[f"{sc}|tax_free_childcare_eligible"][unit[i]]) and b["kids"][i]
                share = open_days(born[i], disabled[i], opened[home[i]], y) / diy
                part = min(1 if sc == "none" else b["entered"][unit[i]] / 4, share)
                right = e * part * min(.2 * float(b["childcare_expenses"][i]), 4000 if disabled[i] else 2000)
                g = law[sc]; m, n = float(x[i]), float(z[i])
                if m != n:
                    g[0] += 1; r = str(b["route"][i]); why = "own award" if r == "award only" else "sibling/family"
                    who[sc][f"{r}, {'up' if n > m else 'DOWN'}, {'part of year' if 0 < share < 1 else 'whole year'}"] += 1; who[sc + " years"][y] += 1; who[sc + " country"][str(b["country"][i])] += 1; who[sc + " age"][int(b["age"][i])] += 1
                    if n < m or r != "award only" and sc == "none": odd.append(f"ODD {sc} {y} {b['names'][i]} {r} {m:.2f}->{n:.2f}")
                    elif len(ex_) < 8: ex_.append(f"{sc} {y} born {born[i]} {r} share {share:.3f} entered {b['entered'][unit[i]]} {m:.2f}->{n:.2f}")
                g[1] += abs(n - right) > .02; g[2] += abs(m - right) > .02; g[3] += abs(n - right) > abs(m - right) + .02
                g[4] = max(g[4], abs(m - right)); g[5] = max(g[5], abs(n - right))
                if abs(n - right) > .02: odd.append(f"LAW {sc} {y} {b['names'][i]} born {born[i]} {b['route'][i]} new {n:.2f} law {right:.2f}")
        x, z = a["none|universal_credit"], b["none|universal_credit"]
        for i in np.flatnonzero(x != z): uc.append(f"UC {y} unit {i} {x[i]:.0f}->{z[i]:.0f} TFC {a['none|' + TFC][unit == i].sum():.0f}->{b['none|' + TFC][unit == i].sum():.0f} hni {b['none|household_net_income'][home[unit == i][0]] - a['none|household_net_income'][home[unit == i][0]]:+.0f}")
    L.append(f"homes {homes}, children {nkids}, results compared {compared}; homes with a moved result {sum(map(len, hm.values()))}; failed {sorted(fails)[:8]}")
    keep = ("tax_free_childcare", "universal_credit", "household_net_income", "forgoes_universal_credit_for_tax_free_childcare", "housing_benefit", "gov_spending", "tax_free_childcare_eligible", "tax_free_childcare_eligible_declaration_periods")
    names = sorted(v for s, v in moved if s == "none" and v not in keep); L.append(f"other results that move: {len(names)}")
    L += [", ".join(names[i:i + 7]) for i in range(0, len(names), 7)]
    L.append(f"same results fail on both: {sorted(str(x) for v, x in fails if v == 'main') == sorted(str(x) for v, x in fails if v == 'new')} {sorted(str(x).split(':')[0] for v, x in fails if v == 'new')}")
    for (sc, v), m in sorted((k, m) for k, m in moved.items() if k[1] in keep): L.append(f"{sc:7} {v:60} {m[0]:4} {m[1]:.2f}..{m[2]:.2f} {min(m[3])}-{max(m[3])}")
    for sc, g in law.items(): L.append(f"LAW {sc} moved {g[0]}, off law new {g[1]} main {g[2]}, further {g[3]}, largest error main {g[4]:.2f} new {g[5]:.2f}")
    for k, c in who.items(): L.append(f"{k}: {dict(sorted(c.items(), key=str))}")
    L += uc[:12] + odd[:15] + ex_
    pytest.fail("\n".join(x[:380] for x in L), pytrace=False)
