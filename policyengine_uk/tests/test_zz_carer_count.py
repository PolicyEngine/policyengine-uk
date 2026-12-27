"""Throwaway: count awards near the limit on main, the bundle and the repair."""

import json
import math
import os
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAIN = "6c0385914294ec17b1383a657db6980a1acd464f"
BUNDLE = "00ae7a88ef86a099b5488f34fc2e1776a07a1969"
WORKER = r'''
import json, sys
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation
assert policyengine_uk.__file__.startswith(sys.argv[3]), policyengine_uk.__file__
year, homes, names = json.load(open(sys.argv[1]))
sit = {"people": {}, "benunits": {}, "households": {}}
for h, (country, people) in enumerate(homes):
    ids = []
    for i, p in enumerate(people):
        n = f"p{h}_{i}"; ids.append(n); sit["people"][n] = {k: {year: v} for k, v in p.items()}
    sit["benunits"][f"b{h}"] = {"members": ids}
    sit["households"][f"h{h}"] = {"members": ids, "country": {year: country}}
sim = Simulation(situation=sit)
out = {}
for n in names:
    out[n] = [float(x) for x in np.asarray(sim.calculate(n, year, map_to="household"))]
json.dump(out, open(sys.argv[2], "w"))
'''


def tree(sha):
    where = Path(tempfile.gettempdir()) / f"tree-{sha[:8]}"
    if not (where / "policyengine_uk").exists():
        subprocess.run(["git", "fetch", "--depth", "1", "origin", sha], cwd=ROOT, check=True)
        subprocess.run(["git", "worktree", "add", "--detach", str(where), sha], cwd=ROOT, check=True)
    return where


def run(where, year, homes, names):
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "worker.py").write_text(WORKER)
        (d / "in.json").write_text(json.dumps([year, homes, names]))
        r = subprocess.run(
            [sys.executable, str(d / "worker.py"), str(d / "in.json"), str(d / "out.json"), str(where)],
            cwd=d, env={**os.environ, "PYTHONPATH": str(where)}, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-3000:]
        return json.loads((d / "out.json").read_text())


LIMIT = {2015: 110, 2016: 110, 2017: 116, 2018: 120, 2019: 123, 2020: 128, 2021: 128, 2022: 132, 2023: 139, 2024: 151, 2025: 196, 2026: 204}
PA = {2015: 10600, 2016: 11000, 2017: 11500, 2018: 11850, 2019: 12500, 2020: 12500}
MAINPT = {2015: 155, 2016: 155, 2017: 157, 2018: 162, 2019: 166, 2020: 183, 2021: 184, 2022: 190}
MAINR = {2022: 1325, 2023: 1200, 2024: 800, 2025: 800, 2026: 800}
YEARPT = {2015: 8060, 2016: 8060, 2017: 8164, 2018: 8424, 2019: 8632, 2020: 9500, 2021: 9568}
MONTH = {2015: 672, 2016: 672, 2017: 680, 2018: 702, 2019: 719, 2020: 792, 2021: 797}
DAYS = {"weekly": 52, "fortnightly": 26, "four-weekly": 13, "monthly": 12}
SHARE = {"weekly": 16.7, "fortnightly": 2.5, "four-weekly": 12.2, "monthly": 68.7}
SPLIT = {2022: {"weekly": (13, 17), "fortnightly": (6, 9), "four-weekly": (3, 4), "monthly": (3, 4)}, 2023: {"weekly": 39, "fortnightly": 20, "four-weekly": 10, "monthly": 9}}


def paydays(year, kind):
    n = DAYS[kind]

    def threshold(annual):
        if kind == "monthly":
            return {9880: 823, 12570: 1048}[annual]
        return math.ceil(round(annual / n, 9))

    if year < 2022:
        return [(n, MONTH[year] if kind == "monthly" else threshold(YEARPT[year]), 1200)]
    if year == 2022:
        a, b = SPLIT[year][kind]
        return [(a, threshold(9880), 1325), (b, threshold(12570), 1325), (n - a - b, threshold(12570), 1200)]
    if year == 2023:
        a = SPLIT[year][kind]
        return [(a, threshold(12570), 1200), (n - a, threshold(12570), 1000)]
    return [(n, threshold(12570), 800)]


def law(year, kind, pence):
    total = 0
    for days, threshold, rate in paydays(year, kind):
        whole, part = divmod(max(0, pence - threshold * 100) * rate, 10000)
        total += days * (whole + (part > 5000))
    return total


def monthly_estimate(year, annual):
    total = 0
    for days, threshold, rate in paydays(year, "monthly"):
        whole, part = divmod(max(0, annual - 1200 * threshold) * rate, 120000)
        total += days * (whole + (part > 60000))
    return total


def count(year):
    rng = random.Random(3636 + year)
    homes, facts = [], []
    pa = PA.get(year, 12570) * 100
    pt = MAINPT.get(year, 241.73)
    for kind, n in DAYS.items():
        for _ in range(1000):
            pay = rng.randint(int(pt * 5200 / n) + 1, int(2 * LIMIT[year] * 5200 / n))
            annual = pay * n
            actual = law(year, kind, pay)
            old = max(0, annual - pt * 5200) * MAINR.get(year, 1200) / 10000
            new = monthly_estimate(year, annual)
            low, high = min(actual, old, new) - 5, max(actual, old, new) + 5
            tax = 0.2 * max(0, annual - pa)
            # Net earnings before NI that leave the limit inside the window.
            charges = round(annual - tax - 52 * (LIMIT[year] * 100 + 1) - rng.uniform(low, high))
            net = annual - tax - actual - charges
            if charges < 0 or charges > (annual - tax - high) / 2:
                continue
            homes.append(("ENGLAND", [dict(age=45, care_hours=40, employment_income=annual / 100, carers_allowance_care_charges=charges / 100)]))
            facts.append((kind, high - low, math.floor(round(net / 52, 6)) <= LIMIT[year] * 100))
    names = ["carers_allowance"]
    res = {k: run(tree(s) if s else ROOT, year, homes, names)["carers_allowance"] for k, s in (("main", MAIN), ("bundle", BUNDLE), ("repair", None))}
    lines = []
    for version in ("bundle", "repair"):
        right = wrong = 0
        cells = []
        for kind in DAYS:
            r = w = n = 0
            for (k, width, due), m, v in zip(facts, res["main"], res[version]):
                if k != kind:
                    continue
                n += 1
                r += width * (((v > 0) == due) and ((m > 0) != due))
                w += width * (((v > 0) != due) and ((m > 0) == due))
            cells.append(f"{kind[:5]} {r / n:.1f}/{w / n:.1f}")
            right += SHARE[kind] * r / n
            wrong += SHARE[kind] * w / n
        lines.append(f"{year} {version}: {' '.join(cells)} => {right / wrong if wrong else 0:.1f}{'' if wrong else ' none wrong'}")
    return lines


NAMES = ["carers_allowance_earnings", "carers_allowance", "carer_support_payment", "universal_credit", "income_tax", "national_insurance", "council_tax_benefit", "household_benefits", "household_net_income"]


def broad(job):
    year, entered = job
    rng = random.Random(99 + year)
    homes, kinds = [], []
    for i in range(320 if not entered else 80):
        country = rng.choice(["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
        kind = "entered" if entered else rng.choice(["employee", "director", "trader"])
        people = []
        for _ in range(rng.choice([1, 2])):
            p = dict(age=rng.randint(19, 70), care_hours=rng.choice([0, 40, 40]), employment_income=rng.randint(700000, 6500000) / 100, employee_pension_contributions=rng.choice([0, rng.randint(0, 500000) / 100]), carers_allowance_care_charges=rng.choice([0, rng.randint(0, 900000) / 100]))
            if kind == "director":
                p["is_full_year_category_a_director"] = True
            if kind == "entered":
                p["ni_class_1_employee"] = rng.randint(0, 300000) / 100
            if kind == "trader":
                p["self_employment_income"] = rng.randint(-300000, 2000000) / 100
            people.append(p)
        homes.append((country, people))
        kinds.append((country[0], kind))
    m, b, r = (run(tree(s) if s else ROOT, year, homes, NAMES) for s in (MAIN, BUNDLE, None))
    moved = {}
    for n in NAMES:
        for i, k in enumerate(kinds):
            if True:
                d = r[n][i] - m[n][i]
                if abs(d) >= 0.0035:
                    moved.setdefault(f"main>repair {n} {'NI' if k[0] == 'N' else 'GB'} {k[1]}", []).append(d)
            d = r[n][i] - b[n][i]
            if abs(d) >= 0.0035:
                moved.setdefault(f"bundle>repair {n} {'NI' if k[0] == 'N' else 'GB'} {k[1]}", []).append(d)
    return [f"{year} {'entered' if entered else ''} " + "; ".join(f"{k}: {len(v)} from {min(v):.2f} to {max(v):.2f}" for k, v in moved.items())]


def show(lines):
    text = "\n".join(line[i : i + 380] for line in lines for i in range(0, len(line), 380))
    raise AssertionError("\n" + text)


def test_count():
    tree(MAIN), tree(BUNDLE)
    with ThreadPoolExecutor(4) as pool:
        show([x for part in pool.map(broad, [(y, e) for e in (False, True) for y in [*LIMIT, 2027, 2030]]) for x in part])
