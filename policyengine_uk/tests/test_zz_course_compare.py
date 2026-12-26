"""Throwaway comparison, not for merging."""
import pickle, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import policyengine_uk

YEARS = range(2015, 2031)

def test_compare(tmp_path):
    here = Path(__file__).parent / "zz_old"; pkg = Path(policyengine_uk.__file__).parent
    for side in ("base", "pr", "new"):
        shutil.copytree(pkg, tmp_path / side / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "*.h5", "__pycache__"))
    I = "policyengine_uk/parameters/gov/hmrc/student_loans/interest_rates"; V = "policyengine_uk/variables/gov/hmrc/student_loans"
    for side, src in (("base", "base"), ("pr", "pr3717")):
        d = tmp_path / side
        for f in ("upper_threshold", "additional_rate"): shutil.copy(here / src / f"{f}.txt", d / I / "plan_2" / f"{f}.yaml")
        shutil.copy(here / src / "rate.txt", d / V / "plan_2_interest_rate.py"); shutil.copy(here / "cap.txt", d / I / "plan_2_and_postgraduate_cap.yaml")
        (d / V / "is_in_plan_2_course_period.py").unlink(); (d / I / "plan_2/course_period_additional_rate.yaml").unlink()
    def run(job):
        side, mode, y = job
        p = subprocess.run([sys.executable, str(here / "driver.py"), str(tmp_path / side), str(y), mode, str(tmp_path / f"{side}-{mode}-{y}.pkl")], capture_output=True, text=True, cwd=tmp_path)
        return "" if p.returncode == 0 else f"{job}: {p.stderr[-500:]}"
    jobs = [(s, "grid", y) for y in YEARS for s in ("base", "pr", "new")] + [(s, m, y) for y in YEARS for s, m in (("pr", "plain"), ("new", "plain"), ("new", "entered"))]
    with ThreadPoolExecutor(4) as ex: errs = [e for e in ex.map(run, jobs) if e]
    L = errs[:4]; kinds = {}
    load = lambda s, m, y: pickle.load(open(tmp_path / f"{s}-{m}-{y}.pkl", "rb"))
    def moved(o, n):
        out = {}
        for v in sorted(set(o["res"]) | set(n["res"])):
            a, b = o["res"].get(v), n["res"].get(v)
            if a is None or b is None: out[v] = "only on one side"
            elif isinstance(a, str) or isinstance(b, str):
                if not (isinstance(a, str) and isinstance(b, str) and a == b): out[v] = "error differs"
            elif a.dtype != b.dtype or not np.array_equal(a, b, equal_nan=a.dtype.kind == "f"): out[v] = int((a != b).sum())
        return out
    for y in YEARS:
        try:
            inc, b = load("base", "grid", y); _, p = load("pr", "grid", y); _, n = load("new", "grid", y)
            law = n[True]; gap = lambda r: np.abs(r - law); worse = gap(n[False]) - gap(b[False]); w = worse > 1e-5; k = int(worse.argmax()); bt = int(worse.argmin())
            L.append(f"GRID {y}: law {law.min():.6f}..{law.max():.6f} new-without==pr {np.array_equal(n[False], p[False])} further than base for {w.sum()} of {len(inc)}, incomes {min((x for x, q in zip(inc, w) if q), default=None)}..{max((x for x, q in zip(inc, w) if q), default=None)}, most {worse[k]:.4f} at {inc[k]}, nearer most {-worse[bt]:.4f} at {inc[bt]}")
        except OSError as e: L.append(str(e))
        try: o, n, e = load("pr", "plain", y), load("new", "plain", y), load("new", "entered", y)
        except OSError as x: L.append(str(x)); continue
        d = 100 * (e["res"]["student_loan_interest_rate"].astype(float) - n["res"]["student_loan_interest_rate"].astype(float)); m = d != 0
        two = (e["plan"] == "PLAN_2") & e["entered"]
        for t in np.array(e["tag"])[m]: kinds[t[0]] = kinds.get(t[0], 0) + 1; kinds[t[1]] = kinds.get(t[1], 0) + 1
        L.append(f"{y}: homes={o['n']} people={len(d)} plan2={(o['plan'] == 'PLAN_2').sum()} vars={len(n['res'])} uncomputed={sum(isinstance(x, str) for x in n['res'].values())} PR->NEW without input: {moved(o, n)}; entered by {e['entered'].sum()} ({two.sum()} on plan 2): {moved(n, e)}; rate moved {m.sum()} all plan2+entered={bool((~m | two).all())} {d.min():.4f}..{d.max():.4f}")
    L.append(f"kinds {kinds}")
    raise AssertionError("\n" + "\n".join("ZZ " + l for l in L))
