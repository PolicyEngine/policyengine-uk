"""Throwaway comparison, not for merging."""
import math, pickle, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import policyengine_uk

RPI = {2014: 2.5, 2015: .9, 2016: 1.6, 2017: 3.1, 2018: 3.3, 2019: 2.4, 2020: 2.6, 2021: 1.5, 2022: 9.0, 2023: 13.5, 2024: 4.3, 2025: 3.2, 2026: 4.1, 2027: 4.32, 2028: 3.03, 2029: 2.98, 2030: 2.29, 2031: 2.18, 2032: 2.23, 2033: 2.29, 2034: 2.34, 2035: 2.39}
CAP = {"2021-07": 5.3, "2021-09": 4.2, "2021-10": 4.1, "2022-01": 4.4, "2022-03": 4.5, "2022-09": 6.3, "2022-12": 6.5, "2023-03": 6.9, "2023-06": 7.1, "2023-09": 7.3, "2023-12": 7.5, "2024-01": 7.6, "2024-03": 7.7, "2024-04": 7.8, "2024-06": 7.9, "2024-08": 8.0, "2024-09": 99, "2026-09": 6.0, "2027-09": 99}
T = {2015: (21000, 41000), 2016: (21000, 41000), 2017: (21000, 41000), 2018: (25000, 45000), 2019: (25725, 46305), 2020: (26575, 47835), 2025: (28470, 51245)}
T |= {y: (27295, 49130) for y in range(2021, 2025)} | {y: (29385, 52885) for y in range(2026, 2030)}
for y in range(2030, 2036): T[y] = tuple(5 * math.ceil(round(t * (1 + RPI[y - 1] / 100) / 5, 6)) for t in T[y - 1])

def law(year, inc, on_course=False):
    lo, hi = T[year]; x = 3 * np.clip((inc - lo) / (hi - lo), 0, 1)
    if on_course: x = np.full(len(inc), 3.0)
    elif year == 2015: x = 0 * x
    tot = 0
    for m in [f"{year}-{i:02d}" for i in range(4, 13)] + [f"{year+1}-{i:02d}" for i in range(1, 4)]:
        ac = int(m[:4]) - (int(m[5:]) < 9); cap = max(((k, v) for k, v in CAP.items() if k <= m), default=("", 99))[1]
        c = np.minimum(RPI[ac] + x, cap)
        if cap == 6.0 and not on_course: c = np.where(inc > lo, c, RPI[ac] + x)
        tot = tot + c
    return tot / 1200

def test_check(tmp_path):
    here = Path(__file__).parent / "zz_check"; pkg = Path(policyengine_uk.__file__).parent
    for side in ("old", "new"): shutil.copytree(pkg, tmp_path / side / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "*.h5", "__pycache__"))
    q = tmp_path / "old/policyengine_uk"
    for f in ("upper_threshold", "additional_rate"): shutil.copy(here / f"{f}.txt", q / "parameters/gov/hmrc/student_loans/interest_rates/plan_2" / f"{f}.yaml")
    shutil.copy(here / "plan_2_interest_rate.txt", q / "variables/gov/hmrc/student_loans/plan_2_interest_rate.py")
    out = []
    def run(job):
        side, y = job
        a = [str(here / "driver.py"), str(tmp_path / side), str(y), str(tmp_path / f"{side}{y}.pkl")] if y else [str(here / "once.py"), str(tmp_path / side)]
        p = subprocess.run([sys.executable, *a], capture_output=True, text=True, cwd=tmp_path)
        return (side, y, p.stdout, "" if p.returncode == 0 else p.stderr[-350:])
    jobs = [(s, y) for y in [2015, 2016, 2018, 2019, 2020, 2022, 2025, 2026, 2030] for s in ("old", "new")]
    with ThreadPoolExecutor(4) as ex:
        for side, y, o, e in ex.map(run, jobs):
            if e: out.append(f"ERR {side}{y} {e}")
            if not y: out += [f"{side} {l}" for l in o.splitlines()]
    tot = {}
    def year_check(y):
        try: o, n = (pickle.load(open(tmp_path / f"{s}{y}.pkl", "rb")) for s in ("old", "new"))
        except OSError: return
        moved = {}
        for v, a in o["res"].items():
            b = n["res"][v]
            if isinstance(a, str) or isinstance(b, str):
                if not (isinstance(a, str) and isinstance(b, str) and a == b): moved[v] = "error"
            elif not np.array_equal(a, b, equal_nan=a.dtype.kind == "f"): moved[v] = int((a != b).sum())
        inc = n["inc"]; assert np.array_equal(inc, o["inc"])
        s = n["simple"]; pure = (s >= 0) & (y < 2029); gap = np.abs(inc - s)[pure].max(initial=0)
        W = law(y, inc); a, b = (x["res"]["plan_2_interest_rate"].astype(float) for x in (o, n)); p2 = n["plan"] == "PLAN_2"
        eo, en = np.abs(a - W), np.abs(b - W)
        sl = n["res"]["student_loan_interest_rate"]; assert np.array_equal(sl[p2], n["res"]["plan_2_interest_rate"][p2])
        w = ~p2 & (sl != o["res"]["student_loan_interest_rate"]); i = en.argmax()
        c = n["kind"] == "on_course"; C = law(y, inc, True)
        out.append(f"{y} homes={n['homes']} ppl={len(inc)} p2={p2.sum()} vars={len(o['res'])} moved={moved} other_plans_moved={w.sum()} paygap={gap:.4f} old_off_law={(eo > 2e-7).sum()} max={100*eo.max():.4f} NEW_off_law={(en > 2e-7).sum()} max={100*en.max():.5f}@{inc[i]:.2f} FURTHER={(en > eo + 2e-7).sum()} course_further={((np.abs(b-C) > np.abs(a-C)+2e-7) & c).sum()}/{c.sum()} src={n['src']}")
        for k in set(n["kind"][a != b]): tot.setdefault(k, 0); tot[k] += int(((n["kind"] == k) & (a != b) & p2).sum())
    for y in range(2015, 2036):
        try: year_check(y)
        except Exception as e: out.append(f'{y} CHECK FAILED {type(e).__name__} {e}'[:300])
    out += [f"H {T}", f"kinds {tot}"]
    raise AssertionError("\n" + "\n".join("QQ " + l for l in out))
