"""Throwaway comparison for a review: not for merging."""

import fcntl
import os
import pickle
import random
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

MAIN = "3099b82e2318560c8c168aa53ed5e04f21f2e03b"
CPS = "gov.contrib.cps.marriage_tax_reforms."
SW = {
    "HICBC": {"gov.contrib.conservatives.cb_hitc_household": True},
    "MA": {CPS + "expanded_ma.remove_income_condition": True},
    "MARATE": {CPS + "expanded_ma.ma_rate": 0.5},
    "MAKID": {CPS + "expanded_ma.remove_income_condition": True, CPS + "expanded_ma.max_child_age": 6, CPS + "expanded_ma.ma_rate": 1},
    "IT": {CPS + "marriage_neutral_it.neutralise_income_tax": True},
    "SCP": {"gov.contrib.scotland.scottish_child_payment.in_effect": True},
}
ALL = ["2015-01-01.2045-12-31"]
SPANS = {
    "mid": (["2027-04-06.2029-04-05"], {2027, 2028}),
    "start": (["2028-01-01.2100-12-31"], set(range(2028, 2040))),
    "end": (["2015-01-01.2025-12-31"], set(range(2015, 2026))),
    "gap": (["2024", "2026", "2030"], {2024, 2026, 2030}),
    "halfyear": (["2027-10-01.2028-09-30"], None),
}
REGIONS = ["LONDON", "NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "SCOTLAND"]
KEYS = """CB_HITC income_tax marriage_allowance allowances net_income adjusted_net_income
scottish_child_payment child_benefit household_net_income universal_credit pension_credit gov_balance
income_tax_charges marriage_allowance_reduction_at_stake winter_fuel_allowance is_higher_earner""".split()


def homes(seed, n, years, mode="plain"):
    """mode plain: no roles entered. roles: everyone's role and status entered. mixed: only one home in three enters them."""
    r = random.Random(seed)
    P, B, H, info = {}, {}, {}, []

    def money(d, adult=True):
        pay = r.choice([0, 0, 9000, 12570, 20000, 30000, 45000, 49000, 50270, 60000, 61000, 80000, 100000, 130000])
        d["employment_income"] = {y: pay for y in years}
        for v, c in (("self_employment_income", [0, 0, 0, 5000, 40000, -8000]), ("savings_interest_income", [0, 0, 400, 9000]),
                     ("dividend_income", [0, 0, 700, 20000]), ("property_income", [0, 0, 0, 7000]), ("gift_aid", [0, 0, 0, 300]),
                     ("personal_pension_contributions", [0, 0, 0, 3000]), ("employee_pension_contributions", [0, 0, 1500])):
            if r.random() < 0.5:
                x = r.choice(c)
                d[v] = {y: x for y in years}

    for h in range(n):
        shape = r.choice(["couple", "couple", "couple", "single", "gap", "gapkid", "pension", "cohab"])
        kids = r.choice([0, 1, 1, 2]) if shape != "gapkid" else 1
        enters = mode == "roles" or (mode == "mixed" and h % 3 == 0)
        ages = {"couple": (38, 36), "single": (33,), "gap": (58, 34), "gapkid": (50, 27), "pension": (72, 69), "cohab": (30, 31)}[shape]
        members = []
        truth = {"h": h, "shape": shape, "adults": [], "kids": [], "enters": enters}

        def add(tag, age, role, status):
            name = f"{tag}{h}"
            d = P[name] = {"age": {y: age for y in years}}
            if enters:
                d["is_claimant_or_partner"] = {y: role for y in years}
                d["marital_status"] = {y: status for y in years}
            members.append(name)
            info.append(truth)
            return d

        couple = len(ages) == 2
        for i, a in enumerate(ages):
            d = add("ab"[i], a, True, "MARRIED" if couple and shape != "cohab" else "SINGLE")
            money(d)
            truth["adults"].append(f"{'ab'[i]}{h}")
        for k in range(kids):
            age = r.choice([0, 0, 1, 4, 7, 11, 15, 18])
            d = add(f"k{k}_", age, False, "SINGLE")
            d["would_claim_scp"] = {y: True for y in years}
            if age == 18:
                d["current_education"] = {y: "UPPER_SECONDARY" for y in years}
            if r.random() < 0.15:
                d["savings_interest_income"] = {y: 45000 for y in years}
            truth["kids"].append(f"k{k}_{h}")
        u = {"members": list(members), "would_claim_child_benefit": {y: True for y in years}, "child_benefit_opts_out": {y: False for y in years}, "would_claim_uc": {y: r.random() < 0.8 for y in years}}
        if enters:
            u["is_married"] = {y: couple and shape != "cohab" for y in years}
        B[f"u{h}"] = u
        if r.random() < 0.25:
            first = list(members)
            d = add("z", r.choice([22, 45, 80]), True, "SINGLE")
            money(d)
            B[f"v{h}"] = {"members": [f"z{h}"], "would_claim_uc": {y: False for y in years}}
            if enters:
                B[f"v{h}"]["is_married"] = {y: False for y in years}
        H[f"h{h}"] = {"members": members, "region": {y: REGIONS[h % 6] for y in years}, "rent": {y: r.choice([0, 6000]) for y in years}}
    return {"people": P, "benunits": B, "households": H}, info


def reform_of(name, keys):
    changes = {}
    for part in name.split("+"):
        for path, value in SW[part].items():
            changes[path] = {k: value for k in keys}
    return changes


def table(sim, names, years):
    out = {}
    for y in years:
        for v in names:
            variable = sim.tax_benefit_system.variables.get(v)
            if variable is None:
                continue
            when = f"{y}-06" if variable.definition_period == "month" else y
            if variable.definition_period not in ("month", "year"):
                continue
            try:
                out[v, y] = np.asarray(sim.calculate(v, when)), variable.entity.key
            except Exception as error:
                out[v, y] = type(error).__name__, "error"
    return out


def job_law(k):
    """Every variable with no reform, 600 homes, four years each."""
    from policyengine_uk import Simulation

    years = list(range(2015 + 4 * k, 2019 + 4 * k))
    situation, _ = homes(100 + k, 600, years, ["plain", "mixed", "roles", "plain"][k])
    t = time.time()
    sim = Simulation(situation=situation)
    built = time.time() - t
    t = time.time()
    sim.calculate("household_net_income", years[0])
    first = time.time() - t
    # Before anything else, so that both sides ask in the same order.
    names = sorted(sim.tax_benefit_system.variables)
    return {"law": table(sim, names, years), "secs": (built, first, time.time() - t)}


RYEARS = [2016, 2022, 2025, 2026, 2027, 2028, 2030]
CPS_YEARS = [2017, 2025, 2027, 2028]


def size(name):
    """Fewer homes and years for the slow CPS reforms."""
    return (110, RYEARS) if name in ("HICBC", "SCP") else (48, CPS_YEARS)



def job_reform(name, mode, spans):
    from policyengine_uk import Simulation

    n, ryears = size(name)
    situation, _ = homes(500 + sum(map(ord, name)), n, ryears, mode)
    began, spent = time.time(), []
    if name == "SCP":
        for u, d in situation["benunits"].items():
            if u[0] == "u" and int(u[1:]) % 4:
                d["universal_credit"] = {y: 5000 for y in ryears}
    out = {"law": table(Simulation(situation=situation), KEYS, ryears)}
    full = Simulation(situation=situation, reform=reform_of(name, ALL))
    out["full"] = table(full, KEYS, ryears)
    out["fullbase"] = table(full.baseline, KEYS, ryears)
    spent.append(time.time() - began)
    if "zz-main" in os.environ.get("PYTHONPATH", ""):
        spans = spans[:1]
    for s in spans:
        if time.time() - began > 420:
            break
        sim = Simulation(situation=situation, reform=reform_of(name, SPANS[s][0]))
        order = ryears[::-1] if s in ("mid", "gap") else ryears
        out[s] = table(sim, KEYS, order)
        spent.append(time.time() - began)
    out["spent"] = spent
    return out


def job_deep(kind):
    """How deep the income split's calculations go, and whether they end."""
    from policyengine_uk import Simulation

    out, began = {}, time.time()

    def attempt(situation, v, y, limit, reform):
        sim = Simulation(situation=situation, reform=reform)
        old = sys.getrecursionlimit()
        sys.setrecursionlimit(limit)
        try:
            return "ok " + str(round(float(np.asarray(sim.calculate(v, y), dtype=float).sum()), 2)), ""
        except Exception as error:
            sys.setrecursionlimit(20000)
            text = str(error)
            return f"{type(error).__name__} {text[:130]}", text
        finally:
            sys.setrecursionlimit(old)

    split = reform_of("IT", ALL)
    if kind == "same":
        situation, _ = homes(500 + sum(map(ord, "IT")), 48, CPS_YEARS, "mixed")
        sim = Simulation(situation=situation, reform=split)
        for v in KEYS:
            try:
                sim.calculate(v, 2017)
                out["in order", v] = "ok"
            except Exception as error:
                text = str(error)
                out["in order", v] = type(error).__name__ + " " + text[:200] + " ... " + text[-300:].replace("\n", ";") + f" stack lines {text.count(chr(10))}"
        for v, limit in (("winter_fuel_allowance", 1000), ("winter_fuel_allowance", 1100), ("winter_fuel_allowance", 900), ("household_net_income", 1000), ("household_net_income", 900)):
            if time.time() - began < 700:
                out["alone", v, limit] = attempt(situation, v, 2017, limit, split)[0]
    else:
        situation, _ = homes(777, 10, [2017, 2026], kind)
        for y in (2017, 2026):
            for v in ("winter_fuel_allowance", "household_net_income", "pension_credit", "income_tax"):
                for name, reform in (("split", split), ("none", None)):
                    if name == "none" and v != "household_net_income":
                        continue
                    for limit in (1000, 900, 800, 700):
                        if time.time() - began > 700:
                            break
                        r = attempt(situation, v, y, limit, reform)[0]
                        out[name, v, y, limit] = r
                        if not r.startswith("ok"):
                            break
    return {"law": {}, "deep": out}


def job_scan(name, odd):
    """In which years the calculations end at Python's own limit."""
    from policyengine_uk import Simulation

    out, began = {}, time.time()
    for y in range(2025 - odd, 2014, -2):
        situation, _ = homes(777, 10, [y], "plain")
        for v in ("household_net_income", "winter_fuel_allowance"):
            if time.time() - began > 560:
                continue
            try:
                sim = Simulation(situation=situation, reform=reform_of(name, ALL))
                out[name, v, y] = "ok " + str(round(float(np.asarray(sim.calculate(v, y), dtype=float).sum()), 2))
            except Exception as error:
                out[name, v, y] = type(error).__name__ + " " + str(error)[:90].replace(chr(10), ";")
    return {"law": {}, "deep": out}


JOBS = {f"law{k}": (job_law, (k,)) for k in range(4)}
for n in ("IT", "MA+IT+HICBC"):
    for odd in (0, 1):
        JOBS[f"deepscan-{n.replace('+', '')}-{odd}"] = (job_scan, (n, odd))
for n in ("same", "plain", "mixed", "roles"):
    JOBS[f"deep-{n}"] = (job_deep, (n,))
for n in ("HICBC", "MA", "MARATE", "MAKID", "IT", "SCP"):
    JOBS[f"{n}-plain"] = (job_reform, (n, "plain", list(SPANS)))
for n in ("HICBC", "IT", "MA"):
    JOBS[f"{n}-mixed"] = (job_reform, (n, "mixed", ["mid"]))
    JOBS[f"{n}-roles"] = (job_reform, (n, "roles", ["mid"]))


def main_tree():
    root = "/tmp/zz-main"
    with open("/tmp/zz-main.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not os.path.exists(root + "/done"):
            subprocess.run(["git", "fetch", "--quiet", "--depth=1", "https://github.com/PolicyEngine/policyengine-uk", MAIN], check=True)
            os.makedirs(root)
            tar = subprocess.run(["git", "archive", MAIN], check=True, capture_output=True).stdout
            subprocess.run(["tar", "x", "-C", root], input=tar, check=True)
            open(root + "/done", "w").close()
    return root


def side(job, root):
    out = f"/tmp/zz-{job}-{os.path.basename(root)}.pickle"
    done = subprocess.run([sys.executable, os.path.abspath(__file__), job, out, root], cwd=root, env=dict(os.environ, PYTHONPATH=root), capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-1500:]
    with open(out, "rb") as f:
        found = pickle.load(f)
    assert found["file"].startswith(root + "/"), found["file"]
    return found


def same(a, b):
    if a[1] == "error" or b[1] == "error":
        return a[1] == b[1] and str(a[0]) == str(b[0])
    return a[0].dtype == b[0].dtype and a[0].tobytes() == b[0].tobytes()


def gaps(a, b):
    return [k for k in a if k not in b or not same(a[k], b[k])] + [k for k in b if k not in a]


def compare(job):
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    root = main_tree()
    with ThreadPoolExecutor(2) as pool:
        old, new = pool.map(lambda r: side(job, r), (root, here))
    lines = [f"JOB {job} secs main {old['all']:.0f} branch {new['all']:.0f}"]
    if job.startswith("deep"):
        for k in list(old["deep"]) + [k for k in new["deep"] if k not in old["deep"]]:
            lines.append(f"{k}: main {old['deep'].get(k)} | branch {new['deep'].get(k)}")
        return lines
    g = gaps(old["law"], new["law"])
    errors = [k for k in new["law"] if new["law"][k][1] == "error"]
    lines.append(f"law: {len(new['law'])} results, {len(g)} not equal to the bit {g[:10]}; errors {len(errors)} {errors[:4]}")
    if job.startswith("law"):
        for v in ("universal_credit", "scottish_child_payment", "pension_credit", "marriage_allowance", "CB_HITC", "income_tax", "housing_benefit", "child_benefit"):
            lines.append(v + " above nil " + str([int((new["law"][v, y][0] > 0).sum()) for y in range(2015 + 4 * int(job[-1]), 2019 + 4 * int(job[-1])) if (v, y) in new["law"] and new["law"][v, y][1] != "error"]))
        lines.append(f"build, first, all: main {old['secs']} branch {new['secs']}")
        return lines
    name, mode, spans = JOBS[job][1]
    n, ryears = size(name)
    situation, info = homes(500 + sum(map(ord, name)), n, ryears, mode)
    lines.append(f"seconds main {old['spent']} branch {new['spent']}")
    lines.append(f"baseline beside full: {len(gaps(new['law'], new['fullbase']))} differ")
    for s in spans:
        if s not in new:
            lines.append(f"{s}: not run, out of time")
            continue
        years = SPANS[s][1]
        if years is None:
            for y in ryears:
                a = {k: v for k, v in new[s].items() if k[1] == y}
                off = len(gaps(a, {k: v for k, v in new["law"].items() if k[1] == y}))
                on = len(gaps(a, {k: v for k, v in new["full"].items() if k[1] == y}))
                if off or on == 0:
                    lines.append(f"{s} {y}: differs from no reform in {off}, from reform in {on}")
            continue
        out = {k: v for k, v in new["law"].items() if k[1] not in years}
        g1 = gaps(out, {k: v for k, v in new[s].items() if k[1] not in years})
        ins = {k: v for k, v in new["full"].items() if k[1] in years}
        g2 = gaps(ins, {k: v for k, v in new[s].items() if k[1] in years})
        if s not in old:
            old = {**old, s: {}}
        m1 = gaps({k: v for k, v in old["law"].items() if k[1] not in years}, {k: v for k, v in old[s].items() if k[1] not in years})
        m2 = gaps({k: v for k, v in old["full"].items() if k[1] in years}, {k: v for k, v in old[s].items() if k[1] in years})
        lines.append(f"{s}: branch outside {len(g1)}/{len(out)} inside {len(g2)}/{len(ins)} {g1[:4]} {g2[:4]}; main outside {len(m1)} inside {len(m2)}")
    # The reform on in every year: branch against main.
    names = list(situation["people"])
    house = np.array([t["h"] for t in info])
    first = {}
    for i, t in enumerate(info):
        first.setdefault(t["h"], t)
    moved = {}
    for v, y in new["full"]:
        a, b = old["full"][v, y], new["full"][v, y]
        if same(a, b) or a[1] == "error" or b[1] == "error":
            if not same(a, b):
                lines.append(f"error {v} {y} {str(a[0])[:60]} {str(b[0])[:60]}")
            continue
        d = b[0].astype(float) - a[0].astype(float)
        where = {"person": house, "household": np.arange(n)}.get(b[1])
        if where is None:
            where = np.array([int(x[1:]) for x in situation["benunits"]])
        for i in np.flatnonzero(d):
            t = first[int(where[i])]
            kidinc = any("savings_interest_income" in situation["people"][k] for k in t["kids"])
            old18 = any(list(situation["people"][k]["age"].values())[0] == 18 for k in t["kids"])
            baby = any(list(situation["people"][k]["age"].values())[0] == 0 for k in t["kids"])
            kind = (t["shape"], "kidincome" if kidinc else "", "baby" if baby else "", "enters" if t["enters"] else "")
            s = moved.setdefault((v, kind), [0, 0, 0.0, 0.0, set(), None])
            s[0 if d[i] > 0 else 1] += 1
            s[2], s[3] = max(s[2], d[i]), min(s[3], d[i])
            s[4].add(y)
            s[5] = s[5] or (int(where[i]), y, float(a[0][i]), float(b[0][i]))
    lines.append(f"FULL branch against main, {len(moved)} kinds")
    for (v, kind), s in sorted(moved.items(), key=lambda x: (x[0][0] not in KEYS[:14], x[0])):
        if v in ("gov_tax", "gov_balance", "gov_spending", "hbai_household_net_income", "income_tax_pre_charges", "earned_income_tax"):
            continue
        lines.append(f"  {v} {'/'.join(k for k in kind if k)} +{s[0]}-{s[1]} [{s[3]:.2f},{s[2]:.2f}] years {min(s[4])}-{max(s[4])}({len(s[4])}) e.g. {s[5]}")
    shown = set()
    for (v, kind), s in moved.items():
        if v in ("CB_HITC", "income_tax", "scottish_child_payment") and (v, kind) not in shown and len(shown) < 8:
            shown.add((v, kind))
            h = s[5][0]
            lines.append(f"HOME {h} {kind} " + "; ".join(n + " " + " ".join(f"{k}={list(x.values())[0]}" for k, x in p.items() if isinstance(x, dict)) for n, p in situation["people"].items() if n in situation["benunits"][f"u{h}"]["members"]))
    return lines


if __name__ == "__main__":
    import warnings

    warnings.filterwarnings("ignore")
    sys.path[:] = [sys.argv[3]] + [p for p in sys.path if not p.endswith("policyengine_uk/tests")]
    import policyengine_uk

    began = time.time()
    fn, args = JOBS[sys.argv[1]]
    found = fn(*args)
    found["file"], found["all"] = policyengine_uk.__file__, time.time() - began
    with open(sys.argv[2], "wb") as f:
        pickle.dump(found, f)
else:
    import base64
    import zlib

    import pytest

    def pack(tag, lines):
        text = "\n".join(line[:3000] for line in lines)
        packed = base64.b64encode(zlib.compress(text.encode(), 9)).decode()
        pytest.fail("\n".join(f"Z{tag:02d}{k:02d}:" + packed[380 * k : 380 * k + 380] for k in range(len(packed) // 380 + 1)), pytrace=False)

    @pytest.mark.parametrize("job", [j for j in JOBS if j.startswith("law")])
    def test_law(job):
        pack(list(JOBS).index(job), compare(job))

    @pytest.mark.parametrize("job", [j for j in JOBS if j.endswith("-plain")])
    def test_plain(job):
        pack(list(JOBS).index(job), compare(job))

    @pytest.mark.parametrize("job", [j for j in JOBS if j.endswith(("-mixed", "-roles"))])
    def test_entered(job):
        pack(list(JOBS).index(job), compare(job))

    @pytest.mark.parametrize("job", [j for j in JOBS if j.startswith("deep")])
    def test_deep(job):
        pack(list(JOBS).index(job), compare(job))
