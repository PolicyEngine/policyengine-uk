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
NAMES = ["household_net_income", "gov_balance", "income_tax", "carers_allowance", "pension_tax_allowance"]
PEN = "gov.contrib.conservatives.pensioner_personal_allowance"
ORD = "gov.hmrc.income_tax.allowances.personal_allowance.amount"
X = "gov.contrib.cps.marriage_tax_reforms.expanded_ma."
REFORMS = {
    "none": None, "pen20k": {PEN: 20000}, "ord20k": {ORD: 20000}, "pen9k": {PEN: 9000}, "ord13k": {ORD: 13000}, "pen12.8k": {PEN: 12800}, "ord12.8k": {ORD: 12800},
    "cps": {X + "remove_income_condition": True, X + "max_child_age": 0, X + "ma_rate": 0.15}, "cps1": {X + "remove_income_condition": True, X + "max_child_age": 0, X + "ma_rate": 1},
    "cps+pen": {X + "remove_income_condition": True, X + "max_child_age": 0, X + "ma_rate": 0.15, PEN: 20000}, "cps+ord": {X + "remove_income_condition": True, X + "max_child_age": 0, X + "ma_rate": 0.15, ORD: 20000},
    "cps1+pen": {X + "remove_income_condition": True, X + "max_child_age": 0, X + "ma_rate": 1, PEN: 20000}, "cps1+ord": {X + "remove_income_condition": True, X + "max_child_age": 0, X + "ma_rate": 1, ORD: 20000},
}
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"]
ONLY_HERE = ("pen", )


def homes(year, n):
    rng = np.random.default_rng(year + 7)
    people, units, houses = {}, {}, {}
    lims = [0, 12570, 12570.01, 13036.4, 13186.4, 17570, 20000, 20000.01, 50270, 50270.01, 57700, 100000, 100000.5, 110000, 125140, 140000, 11310, 18000]
    for h in range(n):
        members = []
        for f in range(2 if rng.random() < 0.25 else 1):
            kind = rng.choice(["old", "mixed", "young"], p=[.55, .25, .2])
            size = 2 if kind == "mixed" or rng.random() < 0.55 else 1
            unit = []
            for a in range(size):
                old = kind == "old" or (kind == "mixed" and a == 0)
                p = {"age": int(rng.integers(68, 92)) if old else int(rng.integers(25, 60)), "is_claimant_or_partner": True}
                amt = float(rng.choice(lims)) if rng.random() < 0.5 else round(float(rng.choice([15e3, 6e4, 15e4]) * rng.random()), 2)
                p["private_pension_income" if old else "employment_income"] = amt
                p["state_pension"] = float(rng.choice([0, 6000, 11973])) if old and rng.random() < .6 else 0.
                for q, k, v in ((.15, "employment_income", 8e3), (.12, "self_employment_income", 14e3), (.05, "self_employment_income", -4e3), (.2, "savings_interest_income", 3e3), (.15, "dividend_income", 9e3),
                                (.15, "property_income", 5e3), (.1, "is_blind", True), (.1, "care_hours", 40.), (.1, "gift_aid", 900.), (.1, "capital_gains_before_response", 3e4), (.12, "personal_pension_contributions", 2e3)):
                    if rng.random() < q and k not in p:
                        p[k] = v
                name = f"h{h}f{f}a{a}"
                people[name] = p
                unit.append(name)
            if kind != "old" and rng.random() < .4:
                people[f"h{h}f{f}c"] = {"age": int(rng.integers(0, 12)), "is_claimant_or_partner": False}
                unit.append(f"h{h}f{f}c")
            units[f"h{h}f{f}"] = {"members": unit, "is_married": size == 2 and rng.random() < .8}
            members += unit
        houses[f"h{h}"] = {"members": members, "region": REGIONS[h % 5], "tenure_type": str(rng.choice(["RENT_FROM_COUNCIL", "OWNED_OUTRIGHT"])),
                           "rent": float(rng.choice([0, 6e3])), "council_tax": 1500.0}
    return people, units, houses


def worker(arg):
    year = int(arg)
    t = homes(year, 110)
    import policyengine_uk
    out = {}
    here = "pensioner <= ordinary" in Path(policyengine_uk.__file__).with_name("utils").joinpath("income_tax.py").read_text()
    for k, r in REFORMS.items():
        if k in ("pen9k",) and year != 2026 or k.endswith("12.8k") and year < 2027:
            continue
        if not here and k not in ("none", "ord13k", "cps+ord", "cps1+ord", "pen20k"):
            continue
        out[k] = run_all(t, year, r, NAMES)
    return out


def changed(x, y, sel, names, hhs, skipnames=()):
    """Variables that differ for the selected homes."""
    home = np.array([n.split("f")[0] for n in names])
    s = {len(names): np.array([sel[h] for h in home]), len(hhs): np.array([sel[h] for h in hhs])}
    out = {}
    for q in set(x) & set(y):
        w = differ(x[q], y[q])
        m = s.get(len(w))
        if m is not None:
            w = w & m
        elif w.any():
            continue
        if w.any():
            n = q.split("|")[0]
            out[n] = max(out.get(n, 0), int(w.sum()))
    return out


def table(year):
    a, b = both(__file__, str(year))
    t = homes(year, 110)
    P, hhs, names = t[0], list(t[2]), list(t[0])
    everyone = {h: True for h in hhs}
    adults = {h: [P[n]["age"] for n in names if n.split("f")[0] == h and P[n]["is_claimant_or_partner"]] for h in hhs}
    allold = {h: min(v) > 67 and not any(P[n]["age"] < 20 for n in names if n.split("f")[0] == h) for h, v in adults.items()}
    noold = {h: max(v) < 67 for h, v in adults.items()}
    L = [f"{year}: homes {len(hhs)} all-over-SPA {sum(allold.values())} none-over-SPA {sum(noold.values())}"]
    for k in ("none", "ord20k", "ord13k", "ord12.8k", "cps", "cps1", "cps+ord", "cps1+ord", "pen20k"):
        if k in a and k in b: L.append(f"  main v here {k}: vars changed {len(changed(a[k], b[k], everyone, names, hhs))}")
    if "pen9k" in b: L.append(f"  here pen9k v none: {len(changed(b['none'], b['pen9k'], everyone, names, hhs))}")
    for p, o, base in (("pen20k", "ord20k", "none"), ("pen12.8k", "ord12.8k", "none"), ("cps+pen", "cps+ord", "cps"), ("cps1+pen", "cps1+ord", "cps1")):
        if p not in b: continue
        c = changed(b[o], b[p], allold, names, hhs)
        L.append(f"  here {p} v {o}, all over SPA: vars {len(c)} {dict(sorted(c.items(), key=lambda z: -z[1])[:9])}")
        c = changed(b[base], b[p], noold, names, hhs)
        L.append(f"  here {p} v {base}, none over SPA: vars {len(c)} {dict(list(c.items())[:6])}")
        key = f"household_net_income|{year}"
        g = b[p][key].astype(float) - b[base][key].astype(float)
        g0 = np.where(np.abs(g) < .01, 0, g)
        L.append(f"  here {p} v {base}: gain {(g0>0).sum()} lose {(g0<0).sum()} max {g.max():.2f}")
        for i in np.argsort(g)[:3] if p in ("pen20k", "cps+pen") else np.argsort(g)[:1]:
            if g0[i] < 0:
                dd = []
                for q in sorted(b[p]):
                    n = q.split("|")[0]
                    if n in ("income_tax", "carers_allowance", "pension_credit", "housing_benefit", "council_tax_reduction", "universal_credit", "winter_fuel_payment", "CB_HITC", "marriage_allowance", "pension_tax_allowance", "personal_allowance") and q in b[base]:
                        owner = names if len(b[p][q]) == len(names) else list(t[1]) if len(b[p][q]) == len(t[1]) else hhs
                        z = (b[p][q].astype(float) - b[base][q].astype(float))[np.array([u.split("f")[0] == hhs[i] for u in owner])]
                        if np.abs(z).max() > .005: dd.append(f"{n}{np.round(z,2).tolist()}")
                L.append(f"    {g[i]:+.2f} " + "; ".join(str({k: v for k, v in P[n].items() if k != 'is_claimant_or_partner'}).replace("'", "") for n in names if n.split("f")[0] == hhs[i]) + " " + " ".join(dd))
    it = f"income_tax|{year}"
    d = b["none"][it].astype(float) - b["pen20k"][it].astype(float)
    i = int(np.argmax(d))
    L.append(f"  biggest personal tax saving pen20k {d[i]:.2f}: {P[names[i]]}")
    return "\n".join(l[:395] for l in L)


@pytest.mark.parametrize("years", [(2015,), (2022,), (2026,), (2027,)])
def test_zz(years):
    pytest.fail("\n" + "\n".join(table(y) for y in years), pytrace=False)


if __name__ == "__main__":
    finish(worker)
