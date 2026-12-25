"""Throwaway comparison, not for merging."""
import pickle, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import policyengine_uk

def test_compare(tmp_path):
    here = Path(__file__).parent; pkg = Path(policyengine_uk.__file__).parent
    for side in ("old", "new"):
        shutil.copytree(pkg, tmp_path / side / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "*.h5", "__pycache__"))
    for f in ("upper_threshold", "additional_rate"):
        shutil.copy(here / "zz_old" / f"{f}.txt", tmp_path / "old/policyengine_uk/parameters/gov/hmrc/student_loans/interest_rates/plan_2" / f"{f}.yaml")
    def run(job):
        side, y = job; out = tmp_path / f"{side}{y}.pkl"
        p = subprocess.run([sys.executable, str(here / "zz_old/driver.py"), str(tmp_path / side), str(y), str(out)], capture_output=True, text=True, cwd=tmp_path)
        return "" if p.returncode == 0 else f"{job}: {p.stderr[-600:]}"
    with ThreadPoolExecutor(4) as ex: errs = [e for e in ex.map(run, [(s, y) for y in range(2015, 2031) for s in ("new", "old")]) if e]
    L = errs[:4]; kinds = {}
    for y in range(2015, 2031):
        try: o, n = (pickle.load(open(tmp_path / f"{s}{y}.pkl", "rb")) for s in ("old", "new"))
        except OSError: continue
        moved = {}
        for v, a in o["res"].items():
            b = n["res"][v]
            if isinstance(a, str) or isinstance(b, str):
                if not (isinstance(a, str) and isinstance(b, str) and a == b): moved[v] = "error differs"
            elif not np.array_equal(a, b, equal_nan=a.dtype.kind == "f"): moved[v] = int((a != b).sum())
        a, b = o["res"]["student_loan_interest_rate"].astype(float), n["res"]["student_loan_interest_rate"].astype(float); d = 100 * (b - a); m = d != 0
        for t, p in zip(np.array(o["tag"], dtype=str)[m], o["plan"][m]): kinds[(p, *t)] = kinds.get((p, *t), 0) + 1
        fails = sum(isinstance(x, str) for x in o["res"].values())
        inc = o["res"]["total_income"]
        L.append(f"{y}: homes={o['n']} people={len(d)} plan2={(o['plan']=='PLAN_2').sum()} vars={len(o['res'])} uncomputed={fails} H {o['H']:.0f}->{n['H']:.0f} L={n['L']:.0f} moved={moved} up={(d>0).sum()} max+{d.max():.3f} down={(d<0).sum()} min{d.min():.3f} dropped={o['dropped']}")
    plans = {}; ks = {}; cs = {}
    for (p, k, c), x in kinds.items(): plans[p] = plans.get(p, 0) + x; ks[k] = ks.get(k, 0) + x; cs[c] = cs.get(c, 0) + x
    L += [f"by plan {plans}", f"by kind {ks}", f"by nation {cs}"]
    try:
        o, n = (pickle.load(open(tmp_path / f"{s}2026.pkl.opt", "rb")) for s in ("old", "new"))
        for k in o: L += [f"{k} OLD {o[k]}", f"{k} NEW {n[k]}"]
    except OSError as e: L.append(str(e))
    raise AssertionError("\n" + "\n".join("ZZ " + l for l in L))
