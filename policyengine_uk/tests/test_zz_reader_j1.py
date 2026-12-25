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
NAMES = ["household_net_income", "gov_balance", "wales_childcare_offer"]
REST = ["private_pension_income", "savings_interest_income", "dividend_income", "property_income", "other_investment_income", "maintenance_income", "spousal_maintenance_income",
        "private_transfer_income", "miscellaneous_income", "statutory_sick_pay", "statutory_maternity_pay", "pip_x", "self_employment_income"]
REST.remove("pip_x")
COND = "wales_childcare_offer_parent_condition"
CAP = 100_000_00
NOBEN = {"child_benefit": 0, "would_claim_uc": False}


def split(rng, total, k):
    c = np.sort(rng.integers(0, total + 1, k - 1))
    return np.diff(np.concatenate([[0], c, [total]])).astype(int)


def wage(year, age):
    from policyengine_uk.system import system
    return int(round(float(system.parameters(str(year)).gov.hmrc.minimum_wage.non_apprentice.calc(np.array([age]))[0]) * 100))


def group(kind, year, n, rng):
    """Homes with one tested parent each, and the right answer in whole pence (None: main's is wanted)."""
    out = []
    for i in range(n):
        penny = int(rng.choice([-50, -1, 0, 0, 0, 1, 1, 50]))
        if kind == "cap":
            total = CAP + penny
            k = int(rng.integers(2, 7))
            names = ["employment_income", *rng.choice(REST, k - 1, replace=False)]
            first = int(rng.integers(20_000_00, 90_000_00))
            parts = [first, *split(rng, total - first, k - 1)]
            loss = 0
            if "self_employment_income" not in names and rng.random() < .2:
                loss = int(rng.integers(1, 30_000_00)); names.append("self_employment_income"); parts.append(-loss); parts[0] += loss
            p = {a: int(b) / 100 for a, b in zip(names, parts)}
            work = parts[0] + sum(b for a, b in zip(names, parts) if a == "self_employment_income")
            out.append(([p], NOBEN, total <= CAP and work >= wage(year, 40) * 16 * 52))
        elif kind == "ssi":
            # Taxable benefits that the model adds up itself.
            total = CAP + penny
            a, b = int(rng.integers(100_00, 9_000_00)), int(rng.integers(100_00, 9_000_00))
            p = {"employment_income": (total - a - b) / 100, "esa_contrib_reported": a / 100, "widowed_parents_allowance": b / 100}
            out.append(([p], NOBEN, total <= CAP))
        elif kind == "ss":
            total = CAP + penny
            a, b = int(rng.integers(100_00, 9_000_00)), int(rng.integers(100_00, 9_000_00))
            p = {"employment_income": (total - a - b) / 100, "pension_contributions_via_salary_sacrifice": a / 100, "pension_contributions_via_bonus_sacrifice": b / 100}
            out.append(([p], NOBEN, total <= CAP))
        elif kind == "min":
            age = int(rng.choice([17, 19, 20, 21, 22, 24, 25, 40]))
            least = wage(year, age) * 16 * 52
            total = least + int(rng.choice([-1, 0, 0, 1]))
            if rng.random() < .4:
                loss = int(rng.integers(1, 118_000_00)); parts = (total + loss, -loss)
            elif rng.random() < .3:
                parts = (total, 0)
            else:
                parts = tuple(split(rng, total, 2))
            out.append(([{"age": age, "employment_income": parts[0] / 100, "self_employment_income": parts[1] / 100}], NOBEN, total >= least))
        elif kind == "large":
            total = (CAP if rng.random() < .5 else wage(year, 40) * 16 * 52) + penny
            loss = int(rng.integers(131_072_00, 400_000_00)) - (total if rng.random() < .5 else 0)
            out.append(([{"employment_income": (total + loss) / 100, "self_employment_income": -loss / 100}], NOBEN, wage(year, 40) * 16 * 52 <= total <= CAP))
    return out


def tables(items):
    people, units, houses = {}, {}, {}
    for i, (parents, unit, *_rest) in enumerate(items):
        kids = _rest[1] if len(_rest) > 1 else 1
        m = []
        for j, p in enumerate(parents):
            people[f"h{i}a{j}"] = {"age": 40, "is_claimant_or_partner": True, "hours_worked": 1000.0, **p}; m.append(f"h{i}a{j}")
        for c in range(kids):
            people[f"h{i}c{c}"] = {"age": 3 + 2 * c, "is_claimant_or_partner": False}; m.append(f"h{i}c{c}")
        units[f"h{i}"] = {"members": m, **unit}
        houses[f"h{i}"] = {"members": m, "region": "WALES"}
    return people, units, houses


def cond(items, year):
    from policyengine_uk import Simulation
    t = tables(items)
    s = Simulation(situation=situation(t, year))
    r = np.asarray(s.calculate(COND, year))
    n = list(t[0])
    return np.array([r[n.index(f"h{i}a0")] for i in range(len(items))]), s, t


KINDS = {"cap": 500, "ssi": 300, "ss": 300, "min": 500, "large": 250}


def cb_items(year, per):
    """Real Child Benefit: homes whose other income makes the share up to the limit."""
    return [([{"employment_income": 50_000.0}] + ([{"employment_income": 20_000.0}] if two else []), {"would_claim_uc": False}, None, kids) for two in (0, 1) for kids in (1, 2, 3, 4)]


def worker(arg):
    year = int(arg)
    out = {}
    for kind, n in KINDS.items():
        items = group(kind, year, n, np.random.default_rng(year * 10 + len(kind)))
        out[kind] = cond(items, year)[0]
    base = cb_items(year, 1)
    _, s, t = cond(base, year)
    cb = np.asarray(s.calculate("child_benefit", year)).astype(float)
    out["cbraw"] = cb
    rng = np.random.default_rng(year)
    items = []
    for i, b in enumerate(base):
        c = int(round(cb[i] * 100)); n = len(b[0])
        for r in range(40):
            penny = int(rng.choice([-1, 0, 0, 1]))
            tot2 = 2 * (CAP + penny) - (2 * c if n == 1 else c)   # twice the other income
            other = tot2 // 2
            exact2 = 2 * other + (2 * c if n == 1 else c)
            a, bb = split(rng, other - 30_000_00, 2)
            p = {"employment_income": (30_000_00 + int(a)) / 100, "savings_interest_income": int(bb) / 100}
            if r % 2:
                p = {"employment_income": other / 100}
            items.append(([p] + b[0][1:], b[1], exact2 <= 2 * CAP, b[3]))
    r, s2, t2 = cond(items, year)
    got = np.asarray(s2.calculate("child_benefit", year)).astype(float)
    out["cb"] = r
    out["cbwant"] = np.array([i[2] for i in items])
    out["cbinfo"] = [(len(i[0]), i[3], i[0][0], float(g)) for i, g in zip(items, got)]
    # Any homes at all, for every variable.
    from policyengine_uk.tests.test_listing_order import households
    out["any"] = run_all(tuple(households(year, 150, False).values()), year, None, NAMES)
    return out


def table(year):
    a, b = both(__file__, str(year))
    L = []
    for kind, n in KINDS.items():
        items = group(kind, year, n, np.random.default_rng(year * 10 + len(kind)))
        want = np.array([i[2] for i in items])
        x, y = a[kind], b[kind]
        new = (x == want) & (y != want)
        L.append(f"{year} {kind}: {n} parents, right answer yes {want.sum()}; wrong main {(x!=want).sum()} here {(y!=want).sum()}; main right and here wrong {new.sum()}; differ {(x!=y).sum()}")
        for i in np.flatnonzero(new)[:2]:
            L.append(f"    want {want[i]} {items[i][0][0]}")
    want = a["cbwant"]; x, y = a["cb"], b["cb"]
    new = (x == want) & (y != want)
    L.append(f"{year} child benefit worked out: {len(want)} homes yes {want.sum()}; wrong main {(x!=want).sum()} here {(y!=want).sum()}; main right and here wrong {new.sum()}")
    for i in np.flatnonzero(new)[:3]:
        L.append(f"    want {want[i]} parents {b['cbinfo'][i][0]} kids {b['cbinfo'][i][1]} {b['cbinfo'][i][2]} CB {b['cbinfo'][i][3]!r}")
    p, q = a["any"], b["any"]
    ch = [k for k in set(p) & set(q) if len(p[k]) == len(q[k]) and differ(p[k], q[k]).any()]
    L.append(f"{year} 150 other homes: variables changed {len(ch)} {ch[:5]}; offer paid {(q[f'wales_childcare_offer|{year}'] > 0).sum()}")
    return "\n".join(l[:395] for l in L)


@pytest.mark.parametrize("years", [(2019, 2020, 2021), (2022, 2023), (2024, 2025), (2026, 2027)])
def test_zz(years):
    pytest.fail("\n" + "\n".join(table(y) for y in years), pytrace=False)


if __name__ == "__main__":
    finish(worker)
