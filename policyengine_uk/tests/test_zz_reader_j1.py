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
def one(p, unit=None, home=None, kids=0):
    people = {"a": {"is_claimant_or_partner": True, **p}}
    for c in range(kids):
        people[f"c{c}"] = {"age": 5 + c, "is_claimant_or_partner": False}
    m = list(people)
    return people, {"u": {"members": m, **(unit or {})}}, {"h": {"members": m, "region": "LONDON", **(home or {})}}


D = {"is_full_year_category_a_director": True}
NI = "ni_class_1_employee"
CASES = [
    ("2023 30k", 2023, one({"age": 40, "employment_income": 30000, **D}), None, [NI, "income_tax", "esa_exempt_work_earnings", "ni_class_1_employer"]),
    ("2022 30k", 2022, one({"age": 40, "employment_income": 30000, **D}), None, [NI, "income_tax", "esa_exempt_work_earnings", "ni_class_1_employer"]),
    *[(f"{y} {b} {w}", y, one({"age": g, "date_of_birth": b, "employment_income": w, **D}), None, [NI, "ni_class_1_employer"]) for y, b, w, g in
      ((2022, 19561006, 30000, 66), (2022, 19570306, 30000, 65), (2022, 20061006, 30000, 16), (2023, 19571006, 30000, 66), (2023, 19571006, 120000, 66), (2024, 19581006, 30000, 66))],
    ("UC parent", 2023, one({"age": 40, "employment_income": 30000, "is_parent": True, **D}, kids=2, home={"rent": 15000, "tenure_type": "RENT_PRIVATELY"}), None, [NI, "universal_credit", "household_net_income"]),
    ("carer", 2023, one({"age": 40, "employment_income": 13000, "personal_pension_contributions": 11270, "care_hours": 40, **D}), None, ["carers_allowance", "carers_allowance_earnings", "household_net_income"]),
    ("esa", 2023, one({"age": 40, "employment_income": 13000, "personal_pension_contributions": 8360, "hours_worked": 780, "esa_income_reported": 5000, **D}, unit={"would_claim_uc": False}), None, ["esa_income", "esa_exempt_work_earnings"]),
    ("zero pay floor", 2022, one({"age": 40, "employment_income": 100, "employer_pension_contributions": 12000, **D}), {"gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions": False}, ["employment_income", "adjusted_employer_cost", "baseline_employer_cost"]),
    ("trade+pay 2023", 2023, one({"age": 40, "employment_income": 45000, "self_employment_income": 40000, **D}), None, [NI, "ni_class_4", "national_insurance"]),
    ("under 21 2022", 2022, one({"age": 19, "employment_income": 60000, **D}), None, [NI, "ni_class_1_employer"]),
    ("negative pay", 2023, one({"age": 40, "employment_income": -500, "self_employment_income": -900, **D}), None, [NI, "ni_class_1_employer"]),
    ("mif option", 2023, one({"age": 40, "self_employment_income": 3000, "hours_worked": 1900, **D}), {"gov.dwp.universal_credit.means_test.minimum_income_floor.self_employed_national_insurance": False}, ["uc_minimum_income_floor", "universal_credit"]),
]


def worker(arg):
    from policyengine_uk import Simulation
    out = {}
    for name, year, t, r, vs in CASES:
        r = r and {p: {f"{year}-01-01.2100-12-31": v} for p, v in r.items()}
        s = Simulation(situation=situation(t, year), reform=r)
        out[name] = [round(float(s.calculate(v, year)[0]), 4) for v in vs]
    return out


def test_zz():
    a, b = both(__file__, "x")
    pytest.fail("\n" + "\n".join(f"{n}: " + "; ".join(f"{v} {x} -> {y}" for v, x, y in zip(vs, a[n], b[n])) for n, _, _, _, vs in CASES), pytrace=False)


if __name__ == "__main__":
    finish(worker)
