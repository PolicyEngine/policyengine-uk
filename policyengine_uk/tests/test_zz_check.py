import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

V = "b49a44cd079000f66010beeeac4ea002acbd5a3c"
HERE = Path(__file__).parent


def test_check(tmp_path):
    sys.path.insert(0, str(HERE))
    import zz_check as z

    old = tmp_path / "old"
    old.mkdir()
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", V], check=True)
    subprocess.run(f"git archive {V} policyengine_uk pyproject.toml | tar -x -C {old}", shell=True, check=True)
    src = (HERE / "zz_check.py").read_text()
    (tmp_path / "zz_check.py").write_text(src)
    new = HERE.parents[1]
    env = lambda tree, seed: {**os.environ, "PYTHONPATH": str(tree), "SEED": str(seed)}
    L = []
    alltc = ("working_tax_credit", "child_tax_credit")
    for seed in (9113575, 40417):
        os.environ["SEED"] = str(seed)
        jobs = {}
        for mode, tree in (("base", old), ("off", new), ("on", new), ("own", old), ("ent", old)):
            jobs[mode] = subprocess.Popen([sys.executable, "zz_check.py", mode, f"{mode}.json"], env=env(tree, seed), cwd=tmp_path, stderr=open(tmp_path / f"{mode}.err", "w"))
        for mode, j in jobs.items():
            assert j.wait() == 0, mode + (tmp_path / f"{mode}.err").read_text()[-1500:]
        R = {m: json.load(open(tmp_path / f"{m}.json")) for m in jobs}
        analyse(z, R, L, seed, alltc)
    print("CHECK\n" + "\n".join(L[:84]))
    pytest.fail("see the captured output", pytrace=False)


def analyse(z, R, L, seed, alltc):
    same = lambda a, b: json.dumps(a) == json.dumps(b)
    L.append(f"=== seed {seed}")
    L.append(f"off: {sum(not same(R['off'][p][k], R['base'][p][k]) for p in ('home', 'fam') for k in R['base'][p])} of {len(R['base']['home'])}+{len(R['base']['fam'])} differ")
    hs = z.draw()
    T = {}
    bad = []
    alltc = ("working_tax_credit", "child_tax_credit")
    for n, h in enumerate(hs):
        for f, fam in enumerate(h["fams"]):
            u, y, e = f"{n}.{f}", h["y"], fam["entry"]
            on, base = R["on"]["fam"][u], R["base"]["fam"][u]
            kind = ("no facts" if fam["plain"] else "facts") + (" income entered" if h["alone"] else " last year entered" if e.get(z.PRE, -1) >= 0 else " not entered")
            t = T.setdefault(kind, dict(n=0, rel=0, tc=0, esa=0, care=0, kept=0, up=0, down=0, near=0, far=0, lo=0, hi=0, farmax=0, positive=0))
            t["n"] += 1
            t["positive"] += on["working_tax_credit"] + on["child_tax_credit"] > 0
            rel, tested = z.wanted(fam, y, False)
            w, c = z.award(fam, y, tested)
            lawrel, lawtested = z.wanted(fam, y, True)
            law = sum(z.award(fam, y, lawtested))
            ok = abs(on[z.REL] - float(rel)) < 0.011
            ok2 = abs(on[alltc[0]] - w) < 0.011 and abs(on[alltc[1]] - c) < 0.011
            esa = sum(float(z.esa_award(a, y)) if a.get("_w") else a.get("esa_contrib_reported", 0) for a in fam["adults"])
            care = sum(max(52 * z.CARE[y] - (float(z.esa_award(a, y)) if a.get("_w") else a.get("esa_contrib_reported", 0)), 0) for a in fam["adults"] if a.get("would_claim_carers_allowance"))
            ok3 = abs(on["esa_contrib"] - esa) < 0.02
            ok4 = abs(on["carers_allowance"] + on["carer_support_payment"] - care) < 0.02
            t["rel"] += ok
            t["tc"] += ok2
            t["esa"] += ok3
            t["care"] += ok4
            now, was = (m["working_tax_credit"] + m["child_tax_credit"] for m in (on, base))
            t["kept"] += now == was and on[z.REL] == base[z.REL]
            d = now - was
            t["lo"], t["hi"] = round(min(t["lo"], d), 2), round(max(t["hi"], d), 2)
            t["up"] += d > 0.005
            t["down"] += d < -0.005
            if abs(d) > 0.005:
                e1, e2 = abs(was - law), abs(now - law)
                t["near"] += e2 < e1 - 0.005
                t["far"] += e2 > e1 + 0.005
                t["farmax"] = max(t["farmax"], round(e2 - e1, 2))
            if not (ok and ok2 and ok3 and ok4):
                bad.append(f"BAD {u} {y} {h['nation'][:3]} rel {on[z.REL]:.2f}/{float(rel):.2f} w {on[alltc[0]]:.2f}/{w} c {on[alltc[1]]:.2f}/{c} esa {on['esa_contrib']:.2f}/{esa:.2f} care {on['carers_allowance']:.2f}+{on['carer_support_payment']:.2f}/{care:.2f} base {was:.2f} {fam}"[:900])
    for k in sorted(T):
        L.append(f"{k}: {T[k]}")
    L.append(f"{len(bad)} families off the hand sum")
    L += bad[:6]
    ns = [str(n) for n, h in enumerate(hs) if not all(f["plain"] for f in h["fams"])]
    for ref in ("own", "ent"):
        L.append(f"--- {len(ns)} homes, base with the award entered and the relevant income " + ("by law with last year's income" if ref == "own" else "by the entries"))
        far = []
        for v in z.OUT:
            b, o, w = ({n: R[m]["home"][n][v] for n in ns} for m in ("base", "on", ref))
            m = [n for n in ns if abs(o[n] - b[n]) > 0.01]
            if not m and all(abs(o[n] - w[n]) < 0.06 for n in ns):
                continue
            g = {n: abs(b[n] - w[n]) - abs(o[n] - w[n]) for n in m}
            worse = [n for n in m if g[n] < -0.01]
            far += [(g[n], v, n) for n in worse]
            L.append(f"{v}: {len(m)} move {min([o[n] - b[n] for n in m] + [0]):.2f} to {max([o[n] - b[n] for n in m] + [0]):.2f}; {sum(g[n] > 0.01 for n in m)} nearer (most {max(list(g.values()) + [0]):.2f}), {len(worse)} further (most {-min(list(g.values()) + [0]):.2f}); {sum(abs(o[n] - w[n]) > 0.06 for n in ns)} not equal")
        for g, v, n in sorted(x for x in far if x[1] == "household_net_income" or ref == "ent")[:5]:
            h = hs[int(n)]
            parts = {k: [round(R[m]["home"][n][k]) for m in ("base", "on", ref)] for k in z.OUT if len({round(R[m]["home"][n][k]) for m in ("base", "on", ref)}) > 1}
            L.append(f"FAR {v} {n} {h['y']} by {-g:.2f} {parts} last {[(f['last'], f['entry']) for f in h['fams']]}"[:900])
