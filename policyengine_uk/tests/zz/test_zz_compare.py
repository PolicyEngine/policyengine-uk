"""Throwaway comparison of the repair with main; not for the pull request."""
import collections, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
import numpy as np
import pytest
YEARS = range(2015, 2023)
HERE = Path(__file__).parent
ROOT = HERE.parents[2]
E = "extended_childcare_entitlement_per_child"; T = "targeted_childcare_entitlement"; U = "universal_childcare_entitlement"; W = "extended_childcare_entitlement_total_per_child"

def test_compare(tmp_path):
    from policyengine_uk.tests.test_working_parent_hours_by_term import reaches, statutory_hours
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
    moved = collections.defaultdict(lambda: [0, 0.0, set()]); law = collections.defaultdict(lambda: [0, 0, 0, 0, 0.0, 0.0]); kinds = collections.defaultdict(collections.Counter)
    signs = collections.defaultdict(lambda: [0, 0, 0, 0, 0, 0])
    asked = compared = homes = nkids = 0; ex_ = []
    for y in YEARS:
        try: a, b = (np.load(tmp_path / f"{t}{y}.npz") for t in "ab")
        except Exception as e: L.append(f"{y} {e}"); continue
        asked += int(b["asked"]); homes += int(b["homes"]); nkids += int(b["kids"].sum())
        assert set(a.files) == set(b.files), set(a.files) ^ set(b.files)
        born = b["born"]; England = b["country"] == b"ENGLAND"
        for k in b.files:
            if "|" not in k or k.startswith("in|"): continue
            sc, v = k.split("|"); compared += sc == "none"; x, z = a[k], b[k]
            if x.dtype.kind == "f": d = ~((x == z) | (np.isnan(x) & np.isnan(z)))
            else: d = x != z
            if d.any():
                m = moved[(sc, v)]; m[0] += int(d.sum()); m[2].add(y)
                if x.dtype.kind in "fi": m[1] = max(m[1], float(np.abs(z.astype(float) - x)[d].max()))
                if len(d) == len(born) and sc in ("none", "share", "school share", "total", "total and T"):
                    for i in np.flatnonzero(d)[:3]: ex_.append(f"{sc} {v[:45]} {y} born {born[i]} {x[i]}->{z[i]}")
        for sc in ("T zero", "U zero", "T amount", "U amount", "T and U"):
            k = f"{sc}|household_net_income"; d = b[k] - a[k]; g = signs[sc]
            g[0] += (d > .01).sum(); g[1] += (d < -.01).sum(); g[2] = max(g[2], d.max()); g[3] = min(g[3], d.min())
            for v in (T, U):
                if f"in|{sc}|{v}" not in b.files: g[4] += (a[f"{sc}|{v}"] != a[f"none|{v}"]).sum(); g[5] += (b[f"{sc}|{v}"] != b[f"none|{v}"]).sum()
        rates = b["rates"]
        for sc in ("T zero", "U zero", "T amount", "U amount", "T and U"):
            for i in np.flatnonzero(b["kids"]):
                d = born[i]; bd = date(d // 10000, d // 100 % 100, d % 100); two, three = reaches(bd, 24), reaches(bd, 36)
                school = date(bd.year + 4 + (bd.month >= 9) + 0, 9, 1)
                w, ts, us = [], [], []
                on = b[f"none|{W}"][i] > 0
                for s in (date(y, 4, 1), date(y, 9, 1), date(y + 1, 1, 1)):
                    before = s < school or bool(b["deferred"][i]); r = rates[2] if three < s else rates[1] if two < s else rates[0]
                    # a deferred child's hours: the same bands, without the school limit
                    h = statutory_hours(bd, s) or (30 if b["deferred"][i] and three < s and s >= date(2017, 9, 1) else 0)
                    w.append(min(h, b["hours"][i]) * 38 / 3 * r * on * before); ts.append(two < s <= three and before); us.append(three < s and before)
                def spread(name, terms, own, claim):
                    key = f"in|{sc}|{name}"
                    if key not in b.files: return [own * t for t in terms]
                    q = [float(t) for t in terms]
                    if not claim and any(t and x > 0 for t, x in zip(terms, w)): q = [float(t and x > 0) for t, x in zip(terms, w)]
                    if not any(q): q = w
                    return [b[key][i] * t / (sum(q) or 1) for t in q]
                base = min(b["used"][i], 15) * 38 / 3
                tv = spread(T, ts, base * rates[1] * (b[f"none|{T}"][i] > 0), b["would_claim_targeted_childcare"][i])
                uv = spread(U, us, base * rates[2], b["would_claim_universal_childcare"][i])
                right = sum(max(p - q - r, 0) for p, q, r in zip(w, tv, uv))
                m, n = float(a[f"{sc}|{E}"][i]), float(b[f"{sc}|{E}"][i]); g = law[sc]
                g[0] += abs(m - n) > .005; g[1] += abs(n - right) < abs(m - right) - .01; g[2] += abs(n - right) > abs(m - right) + .01; g[3] += abs(n - right) > .02
                g[4] = max(g[4], abs(m - right)); g[5] = max(g[5], abs(n - right))
                if abs(n - right) > .02 and len(ex_) < 40: ex_.append(f"LAW {sc} {y} born {d} used {b['used'][i]} hrs {b['hours'][i]} defer {b['deferred'][i]} main {m:.2f} new {n:.2f} law {right:.2f}")
                if abs(m - n) > .005: kinds[sc][f"age{int(b['age'][i])}"] += 1
    L.append(f"homes {homes}, children {nkids}, scenario none: {compared} results compared of {asked} asked (both versions)")
    for (sc, v), m in sorted(moved.items()): L.append(f"{sc:12} {v:55} moved {m[0]:5} most {m[1]:.2f} years {min(m[2])}-{max(m[2])} ({len(m[2])})")
    for sc, g in law.items(): L.append(f"LAW {sc:9} moved {g[0]} closer {g[1]} further {g[2]} off now {g[3]}; largest error main {g[4]:.2f} new {g[5]:.2f}; {dict(kinds[sc])}")
    for sc, g in signs.items(): L.append(f"SIGN {sc:9} homes up {g[0]} down {g[1]} most up {g[2]:.2f} down {g[3]:.2f}; other base amount unlike with nothing supplied: main {g[4]} new {g[5]}")
    L += ex_[:25]
    pytest.fail("\n".join(x[:380] for x in L), pytrace=False)
