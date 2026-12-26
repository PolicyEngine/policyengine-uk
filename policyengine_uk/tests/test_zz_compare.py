"""Throwaway comparison with main and the reviewed commit; not for the pull request."""
import collections, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import pytest
HERE = Path(__file__).parent; ROOT = HERE.parents[1]
KINDS = os.environ.get("ZZ", "sweep2028,sweep2018").split(",")
ALL = range(2017, 2031)
NET, HB = "household_net_income", "hbai_household_net_income"
T, U, G = "tax_free_childcare", "universal_credit", "childcare_grant"
def years(kind): return [int(kind[5:9])] if kind.startswith("sweep") else {"y2022": [2022] * 1, "y2023": [2023] * 1}.get(kind, list(ALL))
def size(kind): return 3000 if kind.startswith("sweep") else 700 if kind in ("y2022", "y2023") else 60
@pytest.mark.parametrize("kind", KINDS)
def test_compare(kind, tmp_path):
    from datetime import date
    from policyengine_uk.tests.test_tax_free_childcare_dates import open_days, opening_day
    roots = {"new": ROOT}
    for tag in ("main", "old"):
        r = tmp_path / tag; shutil.copytree(ROOT / "policyengine_uk", r / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"))
        for f in (HERE / f"zz_{tag}").rglob("*.txt"): shutil.copy(f, r / "policyengine_uk" / str(f.relative_to(HERE / f"zz_{tag}"))[:-4])
        for g in (HERE / f"zz_{tag}" / "GONE").read_text().split(): (r / "policyengine_uk" / g).unlink()
        for f in ROOT.glob("*.toml"): shutil.copy(f, r)
        roots[tag] = r
    w = tmp_path / "w.py"; shutil.copy(HERE / "zz_worker.txt", w); D = {}; L = []; paths = set()
    def go(job):
        y, tag = job; r = roots[tag]; o = tmp_path / f"{tag}{y}.npz"
        p = subprocess.run([sys.executable, str(w), kind, str(y), str(size(kind)), str(o)] + (["forced"] if tag == "new" else []), cwd=r, env=dict(os.environ, PYTHONPATH=str(r), OMP_NUM_THREADS="1"), capture_output=True, text=True)
        return y, tag, p, o
    with ThreadPoolExecutor(2) as ex:
        for y, tag, p, o in ex.map(go, [(y, tag) for y in years(kind) for tag in roots]):
            paths.add(p.stdout.strip()[-60:])
            if p.returncode: L.append(f"{tag}{y} rc{p.returncode} {p.stderr[-150:]}")
            else: D[tag, y] = np.load(o)
    c = collections.Counter(); lo = collections.defaultdict(float); hi = collections.defaultdict(float); worse, moves, vs_old = [], collections.defaultdict(set), []; hb = []; best = []; law = []
    hang = collections.defaultdict(lambda: [0, 0.0, 0.0])
    for y in years(kind):
        if any((t, y) not in D for t in roots): continue
        n, m, o = (D[t, y] for t in ("new", "main", "old")); N = len(n[NET]); c["homes"] += N
        c["homes with top-up"] += int((n[T] > 0).sum()); c["homes with award"] += int((n[U] > 0).sum()); c["homes with grant"] += int((n[G] > 0).sum())
        for v in n.files:
            if "|" in v or v not in m.files or n[v].dtype.kind != "f" or len(n[v]) != N: continue
            d = abs(n[v] - m[v]) > .02
            if d.any(): moves[v] |= {(y, i) for i in np.flatnonzero(d)}; lo[v] = min(lo[v], (n[v] - m[v]).min()); hi[v] = max(hi[v], (n[v] - m[v]).max())
        dn, do = n[NET] - m[NET], n[NET] - o[NET]; dold = o[NET] - m[NET]
        plain = ~n["student"] & (n["claims_uc"] | True)
        c["reviewed commit below main, no student"] += int(((dold < -.02) & plain).sum()); c["new below main, no student"] += int(((dn < -.02) & plain).sum()); c["new below main, student"] += int(((dn < -.02) & ~plain).sum()); c["reviewed commit below main, student"] += int(((dold < -.02) & ~plain).sum()); c["new below reviewed"] += int((do < -.02).sum()); c["new above reviewed"] += int((do > .02).sum())
        c["new above main"] += int((dn > .02).sum())
        for i in np.flatnonzero(dn < -.02): worse.append((float(dn[i]), y, i, bool(n["student"][i]), " ".join(f"{k}:{m[v][i]:.0f}/{o[v][i]:.0f}/{n[v][i]:.0f}" for k, v in (("net", NET), ("tfc", T), ("uc", U), ("grant", G), ("ctr", "council_tax_benefit"), ("ded", "uc_deductions"))), str(n["inputs"][i])))
        for i in np.flatnonzero(do < -.02): vs_old.append((float(do[i]), y, int(i), str(bool(n["student"][i])), " ".join(f"{k}:{m[v][i]:.0f}/{o[v][i]:.0f}/{n[v][i]:.0f}" for k, v in (("net", NET), ("tfc", T), ("uc", U), ("grant", G)))))
        choice = n["forgoes|" + T] > n["claims|" + U]
        for v in n.files:
            if v.startswith("claims|"):
                x = n[v] - n["forgoes" + v[6:]]
                for k, w in (("any", n["claims|" + U] > 0), ("real", choice & (n["claims|" + U] > 0) & (n["forgoes|" + T] > 0))):
                    if (abs(x[w]) > .02).any(): hang[k, v[7:]][0] += int((abs(x[w]) > .02).sum()); hang[k, v[7:]][1] = min(hang[k, v[7:]][1], x[w].min()); hang[k, v[7:]][2] = max(hang[k, v[7:]][2], x[w].max())
        dh = n[HB] - m[HB]
        for i in np.flatnonzero((dh < -.02) & (dn >= -.02)): hb.append((float(dh[i]), y, int(i), f"net {dn[i]:+.0f} whd {n['warm_home_discount'][i] - m['warm_home_discount'][i]:+.0f} grant {n[G][i]-m[G][i]:+.0f} tfc {n[T][i]-m[T][i]:+.0f}"))
        single = np.bincount(n["home_of"][np.unique(n["unit_of"], return_index=True)[1]].astype(int), minlength=N) == 1
        for i in range(N):
            top = max(n["claims|" + NET][i] + n["claims|uc_deductions"][i], n["forgoes|" + NET][i]); got = n[NET][i] + n["uc_deductions"][i]
            if got < n["claims|" + NET][i] + n["claims|uc_deductions"][i] - .02: best.append((float(got - top), y, int(i), "BELOW CLAIM"))
            elif got < top - .02 and n["claims_uc"][i]: c["better off not claiming, kept (top-up under award)"] += 1; lo["kept claim"] = min(lo["kept claim"], got - top)
        # The grant by hand, from birth dates: the grant with no Tax-Free Childcare, less the share of the year declared for.
        diy = (date(y + 1, 4, 6) - date(y, 4, 6)).days
        born = [date(d // 10000, d // 100 % 100, d % 100) for d in n["born"].tolist()]
        dis = (n["p|dla"] > 0) | (n["p|pip"] > 0) | (n["p|child_disability_payment"] > 0) | (n["p|adult_disability_payment"] > 0) | (n["p|is_disabled_for_benefits"] > 0) | (n["p|is_blind"] > 0)
        for h in np.flatnonzero(single):
            ppl = np.flatnonzero(n["home_of"] == h); opened = min(max(opening_day(born[i], dis[i]), born[i]) for i in ppl)
            q = n["u|tax_free_childcare_eligible_declaration_periods"][int(n["unit_of"][ppl[0]])] / 4
            share = max([min(q, open_days(born[i], dis[i], opened, y) / diy) for i in ppl if n["p|" + T][i] > 0] or [0])
            hand = n["notfc|" + G][h] * (1 - share); c["grants above nil worked by hand"] += int(hand > .02)
            if abs(hand - n[G][h]) > .05: law.append((y, int(h), round(float(hand), 2), round(float(n[G][h]), 2), round(float(m[G][h]), 2)))
            c["grant further from law than main"] += int(abs(hand - n[G][h]) > abs(hand - m[G][h]) + .05)
            c["grant off the law on main"] += int(abs(hand - m[G][h]) > .05)
    L.insert(0, f"KIND {kind}: " + ", ".join(f"{k} {v}" for k, v in c.items()) + f" paths {len(paths)}")
    L.append("moves vs main: " + "; ".join(f"{v} {len(s)} [{lo[v]:.0f},{hi[v]:.0f}] {min(y for y, _ in s)}-{max(y for y, _ in s)}" for v, s in sorted(moves.items())))
    if lo["kept claim"]: L.append(f"largest gain left by keeping a claim whose award beats the top-up: {-lo['kept claim']:.0f}")
    st = [x for x in worse if x[3]]; pl = [x for x in worse if not x[3]]
    L.append("PLAIN below main: " + (" || ".join(f"{a:.2f} {y} h{i} {t}" for a, y, i, s, t, _ in sorted(pl)[:6]) or "none"))
    for x in sorted(pl)[:2]: L.append("  " + x[5][:900])
    L.append("STUDENT below main: " + (" || ".join(f"{a:.0f} {y} h{i} {t}" for a, y, i, s, t, _ in sorted(st)[:5]) or "none"))
    L.append(f"new below reviewed {len(vs_old)}: " + " || ".join(map(str, sorted(vs_old)[:4])))
    L.append(f"hbai below main while net is not, {len(hb)}: " + " || ".join(map(str, sorted(hb)[:4])))
    L.append(f"choice below its claim: {sorted(best)[:4] or 'none'}")
    for k in ("real", "any"): L.append(f"HANGS ON THE CLAIM ({k}): " + "; ".join(f"{v} {a} [{b:.0f},{e:.0f}]" for (q, v), (a, b, e) in sorted(hang.items()) if q == k))
    L.append(f"grant differs from the hand figure, {len(law)}: {law[:5]}")
    pytest.fail("\n".join(x[i:i + 390] for x in L for i in range(0, len(x), 390)), pytrace=False)
