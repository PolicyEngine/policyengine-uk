import json, os, subprocess, sys, tempfile
from pathlib import Path
import numpy as np

MAIN = "df7b86a87aa5a6c5848e5464753f21a9076cd83e"
SKIP = {"cliff_gap", "is_on_cliff", "marginal_tax_rate", "marginal_tax_rate_wrt_employer_cost"}


def situation(tables, year):
    out = {}
    for plural, table in zip(("people", "benunits", "households"), tables):
        out[plural] = {
            n: {k: v if k == "members" else {year: v} for k, v in r.items()}
            for n, r in table.items()
        }
    return out


def run_all(tables, year, reform, names):
    """Every variable the simulation worked out on the way to these names."""
    from policyengine_uk import Simulation

    r = None
    if reform:
        r = {p: {f"{year}-01-01.2100-12-31": v} for p, v in reform.items()}
    sim = Simulation(situation=situation(tables, year), reform=r)
    for n in names:
        sim.calculate(n, year)
    got = {}
    for name in sim.tax_benefit_system.variables:
        if name in SKIP:
            continue
        h = sim.get_holder(name)
        for p in h.get_known_periods():
            if not str(p).startswith(str(year)):
                continue
            a = h.get_array(p)
            if a is None:
                continue
            a = np.asarray(a)
            if a.dtype.kind in "biuf":
                got[f"{name}|{p}"] = a
            else:
                got[f"{name}|{p}"] = np.asarray(a).astype(str)
    return got


def main_tree():
    d = Path(tempfile.mkdtemp())
    for c in (
        ["git", "init", "-q", "."],
        ["git", "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", MAIN],
        ["git", "checkout", "-q", "FETCH_HEAD"],
    ):
        subprocess.run(c, cwd=d, check=True, capture_output=True)
    return d


def both(file, arg):
    """Run this file's worker on main and on the change at once."""
    here = Path(file).resolve().parents[2]
    old = main_tree()
    ps, outs = [], []
    for k, root in (("main", old), ("here", here)):
        o = tempfile.mktemp(suffix=".pkl")
        outs.append(o)
        ps.append(subprocess.Popen([sys.executable, str(Path(file).resolve()), arg, o], cwd=root,
                  env={**os.environ, "PYTHONPATH": str(root)}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT))
    import pickle
    res = []
    for p, o in zip(ps, outs):
        t = p.communicate()[0].decode()
        if p.returncode:
            raise AssertionError(t[-3000:])
        res.append(pickle.load(open(o, "rb")))
    assert res[0]["file"] != res[1]["file"], res[0]["file"]
    return res


def differ(a, b, tol=0.005):
    if a.dtype.kind == "f" or b.dtype.kind == "f":
        return ~np.isclose(a.astype(float), b.astype(float), rtol=0, atol=tol, equal_nan=True)
    return a != b


def finish(worker):
    import pickle
    import policyengine_uk
    res = worker(sys.argv[1])
    res["file"] = policyengine_uk.__file__
    pickle.dump(res, open(sys.argv[2], "wb"))
import pytest
NAMES = ["household_net_income", "gov_balance", "ni_employer", "salary_sacrifice_pension_ni_employee",
         "salary_sacrifice_pension_ni_employer", "esa_exempt_work_earnings", "adjusted_employer_cost",
         "baseline_employer_cost", "wales_childcare_offer", "carers_allowance", "student_loan_repayment"]
C1 = "gov.hmrc.national_insurance.class_1."
REFORMS = {
    "none": None,
    "ust+cap": {C1 + "thresholds.upper_secondary_threshold": 500, "gov.hmrc.national_insurance.salary_sacrifice_pension_cap": 2000},
    "er16": {C1 + "employer_scale[1].rate": 0.16},
    "ee20": {C1 + "employee_scale[1].rate": 0.2},
}
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"]


def homes(year, n, with_directors):
    rng = np.random.default_rng(year)
    people, units, houses = {}, {}, {}
    lims = [0, 6000, 9100, 11908, 12570, 50270, 50270.01, 52 * 175, 52 * 190, 120000, 999.99]
    for h in range(n):
        members = []
        for f in range(2 if rng.random() < 0.3 else 1):
            pens = rng.random() < 0.2
            unit = []
            for a in range(2 if rng.random() < 0.5 else 1):
                u = rng.random()
                age = int(rng.integers(64, 72)) if pens else int(rng.choice([15, 16, 17, 20, 21, 24])) if u < 0.12 and a else int(rng.integers(18, 67))
                p = {"age": age, "is_claimant_or_partner": True}
                if rng.random() < 0.4:
                    p["date_of_birth"] = int((year - age) * 10000 + rng.integers(4, 13) * 100 + rng.integers(1, 29))
                    p["age"] = age - (p["date_of_birth"] % 10000 > 1006)
                pay = float(rng.choice(lims)) if rng.random() < 0.35 else round(float(rng.choice([15e3, 6e4, 2e5]) * rng.random()), 2)
                if rng.random() < 0.8:
                    p["employment_income"] = pay
                    p["hours_worked"] = float(rng.choice([400, 780, 1900]))
                if rng.random() < 0.3:
                    p["self_employment_income"] = round(float(rng.choice([-9e3, 9e3, 4e4, 9e4]) * rng.random()), 2)
                for q, k, v in ((.15, "pension_contributions_via_salary_sacrifice", 6e3), (.15, "employer_pension_contributions", 5e3),
                                (.15, "personal_pension_contributions", 4e3), (.08, "statutory_maternity_pay", 3e3), (.08, "statutory_sick_pay", 800.),
                                (.1, "savings_interest_income", 2e3), (.12, "care_hours", 40.), (.12, "esa_income_reported", 5e3),
                                (.1, "carers_allowance_reported", 3e3), (.1, "housing_benefit_reported", 3e3), (.1, "is_apprentice", True)):
                    if rng.random() < q:
                        p[k] = v
                d = rng.random() < 0.45
                if with_directors and d:
                    p["is_full_year_category_a_director"] = True
                name = f"h{h}f{f}a{a}"
                people[name] = p
                unit.append(name)
            if not pens and rng.random() < 0.5:
                for c in range(rng.integers(1, 4)):
                    name = f"h{h}f{f}c{c}"
                    people[name] = {"age": int(rng.integers(0, 15)), "is_claimant_or_partner": False}
                    unit.append(name)
            units[f"h{h}f{f}"] = {"members": unit}
            if rng.random() < 0.5:
                units[f"h{h}f{f}"]["would_claim_uc"] = False
            members += unit
        houses[f"h{h}"] = {"members": members, "region": REGIONS[h % 5], "tenure_type": str(rng.choice(["RENT_PRIVATELY", "OWNED_OUTRIGHT"])),
                           "rent": float(rng.choice([0, 9e3])), "council_tax": 1500.0}
    return people, units, houses


def worker(arg):
    year = int(arg)
    out = {}
    for d in (False, True):
        t = homes(year, 260, d)
        for k, r in REFORMS.items():
            if not d and k == "ee20":
                continue
            out[d, k] = run_all(t, year, r, NAMES)
    return out


def table(year):
    a, b = both(__file__, str(year))
    lines = []
    for d in (False, True):
        t = homes(year, 260, d)
        names = list(t[0])
        P = t[0]
        home = np.array([n.split("f")[0] for n in names])
        dirs = np.array([P[n].get("is_full_year_category_a_director", False) for n in names])
        hhs = list(t[2])
        has = np.array([dirs[home == h].any() for h in hhs])
        for k in REFORMS:
            if (d, k) not in a:
                continue
            x, y = a[d, k], b[d, k]
            only = sorted({q.split("|")[0] for q in set(x) ^ set(y)})
            ch, other = {}, set()
            for q in sorted(set(x) & set(y)):
                w = differ(x[q], y[q])
                if w.any():
                    n = q.split("|")[0]
                    ch[n] = max(ch.get(n, 0), int(w.sum()))
                    if len(w) == len(names) and (w & ~dirs).any(): other.add(n)
                    if len(w) == len(hhs) and (w & ~has).any(): other.add(n)
            key = f"household_net_income|{year}"
            g = (y[key].astype(float) - x[key].astype(float))
            w = np.abs(g) > 0.005
            lines.append(f"{year} dir={int(d)} {k}: homes {len(hhs)} directors {dirs.sum()} vars changed {len(ch)} net income changed {w.sum()} (no-director homes {(w & ~has).sum()}) lose {(g<-.005).sum()} min {g.min():.2f} max {g.max():.2f}")
            keep = ["ni_class_1_employee", "ni_class_1_employer", "ni_class_4", "universal_credit", "housing_benefit", "pension_credit", "esa_income", "carers_allowance", "council_tax_reduction", "income_support", "income_tax", "employment_income", "esa_exempt_work_earnings", "ni_class_1_primary_liable"]
            if ch: lines.append("   " + " ".join(f"{n}:{ch[n]}" for n in keep if n in ch) + (f" | non-director vars: {sorted(other)[:14]}" if other else "") + (f" | only one tree: {only[:6]}" if only else ""))
            if d and k == "none":
                ee = sum(y[q].astype(float) for q in y if q.startswith("ni_class_1_employee|") and len(q.split("|")[1]) > 4)
                er = y[f"ni_class_1_employer|{year}"].astype(float)
                inc = y[f"ni_class_1_income|{year}"].astype(float)
                liab = sum(y[q].astype(float) for q in y if q.startswith("ni_class_1_primary_liable|"))
                if year in (2022, 2023):
                    T, r1, r2 = (11908, .1273, .0273) if year == 2022 else (12570, .115, .02)
                    e = inc * liab / 12
                    want = r1 * np.clip(e - T, 0, 50270 - T) + r2 * np.maximum(e - 50270, 0)
                    lines.append(f"   employee NI v law sums, directors: worst {np.abs(ee-want)[dirs].max():.4f}, partly liable {((liab>0)&(liab<12)&dirs).sum()}, charged {(ee[dirs]>0).sum()}")
                    ages = np.array([P[n]["age"] for n in names]); app = np.array([P[n].get("is_apprentice", False) for n in names])
                    th = np.where((ages < 21) | (app & (ages < 25)), 50270, 9100)
                    want = np.maximum(inc - th, 0) * (.1453 if year == 2022 else .138)
                    off = np.abs(er - want)[dirs]
                    lines.append(f"   employer NI v law sums, directors: worst {off.max():.3f} n>0.02 {(off>0.02).sum()}")
                o = np.argsort(g)
                for i in list(o[:4]) + list(o[-2:]):
                    if abs(g[i]) > .005:
                        mem = [n for n in names if n.split("f")[0] == hhs[i]]
                        dd = []
                        for q in sorted(set(x) & set(y)):
                            n = q.split("|")[0]
                            if len(x[q]) == len(names) and q.endswith(str(year)) and n in ("ni_class_1_employee", "ni_class_4", "carers_allowance"):
                                z = (y[q].astype(float) - x[q].astype(float))[home == hhs[i]]
                                if np.abs(z).max() > .005: dd.append(f"{n}{np.round(z,2).tolist()}")
                            if len(x[q]) == len(t[1]) and n in ("universal_credit", "esa_income", "housing_benefit", "pension_credit", "income_support"):
                                hu = np.array([u.split("f")[0] for u in t[1]])
                                z = (y[q].astype(float) - x[q].astype(float))[hu == hhs[i]]
                                if np.abs(z).max() > .005: dd.append(f"{n}{np.round(z,2).tolist()}")
                        lines.append(f"   {g[i]:+.2f} {hhs[i]} " + "; ".join(str({k2: v for k2, v in P[n].items() if k2 in ('age','date_of_birth','employment_income','self_employment_income','is_full_year_category_a_director')}).replace("is_full_year_category_a_director", "DIR").replace("employment_income","ei").replace("'","") for n in mem if P[n]["age"] > 14) + " " + " ".join(dd))
    return "\n".join(l[:395] for l in lines)


@pytest.mark.parametrize("years", [(2022,), (2023,), (2015, 2018, 2021), (2024, 2026, 2029)])
def test_zz(years):
    pytest.fail("\n" + "\n".join(table(y) for y in years), pytrace=False)


if __name__ == "__main__":
    finish(worker)
