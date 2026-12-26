"""Throwaway comparison, not for merging."""
import pickle, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import policyengine_uk

YEARS = range(2015, 2031)
LOW = {2015: 21000, 2016: 21000, 2017: 21000, 2018: 25000, 2019: 25725, 2020: 26575, 2021: 27295, 2022: 27295, 2023: 27295, 2024: 27295, 2025: 28470, 2026: 29385, 2027: 29385, 2028: 29385, 2029: 29385, 2030: 30265}
UP = {2016: 41000, 2017: 41000, 2018: 45000, 2019: 46305, 2020: 47835, 2021: 49130, 2022: 49130, 2023: 49130, 2024: 49130, 2025: 51245, 2026: 52885, 2027: 52885, 2028: 52885, 2029: 52885, 2030: 54465}
RPI = {2014: 2.5, 2015: 0.9, 2016: 1.6, 2017: 3.1, 2018: 3.3, 2019: 2.4, 2020: 2.6, 2021: 1.5, 2022: 9.0, 2023: 13.5, 2024: 4.3, 2025: 3.2, 2026: 4.1}
MKT = [((2021, 7), 5.3), ((2021, 9), 4.2), ((2021, 10), 4.1), ((2022, 1), 4.4), ((2022, 3), None), ((2022, 9), 6.3), ((2022, 12), 6.5), ((2023, 3), 6.9), ((2023, 6), 7.1), ((2023, 9), 7.3), ((2023, 12), 7.5), ((2024, 1), 7.6), ((2024, 3), 7.7), ((2024, 4), 7.8), ((2024, 6), 7.9), ((2024, 8), 8.0), ((2024, 9), None)]

def law(year, income, course, rpi):
    """Per cent, from the regulations, for one person."""
    total = 0
    for k in range(12):
        ym = (year, 4 + k) if k < 9 else (year + 1, k - 8)
        ac = ym[0] if ym[1] >= 9 else ym[0] - 1
        base = max(0, RPI[ac] if ac in RPI else 100 * rpi[ac]); above = income > LOW[year]
        if course: extra = 3
        elif year == 2015 or not above: extra = 0
        else: extra = 3 * min(1, (income - LOW[year]) / (UP[year] - LOW[year]))
        rate = base + extra
        if (course or above) and (2026, 9) <= ym <= (2027, 8): rate = min(rate, 6)
        cap = None
        for start, value in MKT:
            if ym >= start: cap = value
        if cap is not None and rate - cap >= (0.1 - 1e-9 if ym >= (2023, 12) else 0): rate = min(rate, cap)
        total += rate
    return total / 12

def test_check(tmp_path):
    here = Path(__file__).parent / "zz_chk"; pkg = Path(policyengine_uk.__file__).parent
    I = "policyengine_uk/parameters/gov/hmrc/student_loans/interest_rates"; V = "policyengine_uk/variables/gov/hmrc/student_loans"
    for side in ("base", "pr", "new"):
        d = tmp_path / side
        shutil.copytree(pkg, d / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "*.h5", "__pycache__"))
        if side == "new": continue
        s = here / side
        for f in ("upper_threshold", "additional_rate"): shutil.copy(s / f"{f}.txt", d / I / "plan_2" / f"{f}.yaml")
        shutil.copy(s / "rate.txt", d / V / "plan_2_interest_rate.py"); shutil.copy(s / "cap.txt", d / I / "plan_2_and_postgraduate_cap.yaml")
        (d / V / "is_in_plan_2_course_period.py").unlink(); (d / I / "plan_2/course_period_additional_rate.yaml").unlink()
    def run(job):
        side, mode, y = job
        p = subprocess.run([sys.executable, str(here / "driver.py"), str(tmp_path / side), str(y), mode, str(tmp_path / f"{side}-{mode}-{y}.pkl")], capture_output=True, text=True, cwd=tmp_path)
        return "" if p.returncode == 0 else f"{job}: {p.stderr[-600:]}"
    jobs = [(s, m, y) for y in YEARS for s, m in (("base", "plain"), ("pr", "plain"), ("new", "plain"), ("new", "entered"))]
    with ThreadPoolExecutor(4) as ex: lines = [e for e in ex.map(run, jobs) if e][:3]
    def moved(o, n):
        out = {}
        for v in sorted(set(o) | set(n)):
            a, b = o.get(v), n.get(v)
            if a is None or b is None: out[v] = "one side"; continue
            if isinstance(a, str) or isinstance(b, str):
                if type(a) != type(b) or a != b: out[v] = "error differs"
            elif a.dtype != b.dtype or not np.array_equal(a, b, equal_nan=a.dtype.kind == "f"): out[v] = int((a != b).sum())
        return out
    R = "student_loan_interest_rate"
    for y in YEARS:
        try: b, p, n, e = (pickle.load(open(tmp_path / f"{s}-{y}.pkl", "rb")) for s in ("base-plain", "pr-plain", "new-plain", "new-entered"))
        except OSError as x: lines.append(str(x)); continue
        two = n["plan"] == "PLAN_2"; inc = n["income"]; get = lambda d, v=R: 100 * d["res"][v].astype(float)
        after = np.array([law(y, x, False, n["rpi"]) for x in inc]); course = np.array([law(y, x, True, n["rpi"]) for x in inc])
        P = "plan_2_interest_rate"
        truth = np.where(e["ent"], course, after)
        eb, en, ee = np.abs(get(b, P) - after), np.abs(get(n, P) - after), np.abs(get(e, P) - truth)
        eb2 = np.abs(get(b, P) - truth)
        d = (get(n) - get(b)); m = np.abs(d) > 1e-6; de = get(e) - get(n); me = np.abs(de) > 1e-6
        lines.append(f"{y}: homes={n['n']} people={len(inc)} plan2={two.sum()} entered={e['ent'].sum()}/{(e['ent'] & two).sum()} vars={len(n['res'])} unc={sum(isinstance(x, str) for x in n['res'].values())} unknown={n['unknown']} | base>new {moved(b['res'], n['res'])} pr>new {moved(p['res'], n['res'])} new>entered {moved(n['res'], e['res'])} | after-course: err base {eb.max():.5f} new {en.max():.7f} further={(en > eb + 1e-5).sum()} | entered: err {ee.max():.7f} further than base={(ee > eb2 + 1e-5).sum()} | base>new rate {d.min():.4f}..{d.max():.4f} n={m.sum()} all2={bool((~m | two).all())} inc {inc[m].min() if m.any() else None}..{inc[m].max() if m.any() else None} | entered rate {de.min():.4f}..{de.max():.4f} n={me.sum()} inc max {inc[me].max() if me.any() else None} all2={bool((~me | (two & e['ent'])).all())}")
    raise AssertionError("\n" + "\n".join("ZZ " + l for l in lines))
