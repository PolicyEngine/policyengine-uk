import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
from zz_side_lib import ROOT, main_tree, run

WORKER = r'''
import json, sys
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation
assert policyengine_uk.__file__.startswith(sys.argv[3]), policyengine_uk.__file__
year, people, reform, names = json.load(open(sys.argv[1]))
sit = {"people": {}, "benunits": {}, "households": {}}
for i, p in enumerate(people):
    sit["people"][f"p{i}"] = {k: (v if isinstance(v, dict) else {year: v}) for k, v in p.items()}
    sit["benunits"][f"p{i}"] = {"members": [f"p{i}"]}; sit["households"][f"p{i}"] = {"members": [f"p{i}"]}
kw = dict(reform={k: {"2015-01-01.2031-12-31": v} for k, v in reform.items()}) if reform else {}
sim = Simulation(situation=sit, **kw)
out = {n: np.asarray(sim.calculate(n, year), dtype=float).tolist() for n in names}
p = sim.tax_benefit_system.parameters
out["limits"] = []
for m in range(1, 13):
    ni = p(f"{year}-{m:02d}-15").gov.hmrc.national_insurance
    out["limits"].append([float(ni.class_1.employee_scale.thresholds[1]), float(ni.class_1.employee_scale.thresholds[2]), float(ni.class_4.contribution_scale.thresholds[1]), float(ni.class_4.contribution_scale.thresholds[2]), float(ni.class_1.employee_scale.rates[1]), float(ni.class_1.employee_scale.rates[2])])
json.dump(out, open(sys.argv[2], "w"))
'''
NAMES = ["ni_class_1_employee_primary", "ni_class_1_employee_additional", "ni_class_1_employee", "ni_class_2", "ni_class_4_main", "ni_class_4_maximum", "ni_class_4", "national_insurance",
         "esa_exempt_work_earnings", "uc_minimum_income_floor_national_insurance", "pension_credit_self_employment_deductions", "income_tax"]
S = "gov.hmrc.national_insurance.class_1.employee_scale"

def draw(year):
    rng = np.random.default_rng(3667 * 10 + year); people = []
    for i in range(500):
        p = dict(age=int(rng.integers(15, 72)))
        pay = float(rng.choice([rng.uniform(0, 15000), rng.uniform(12000, 60000), rng.uniform(45000, 200000), 12570, 12576, 50270, 50268]))
        kind = i % 5
        if kind in (0, 1, 2, 4): p.update(employment_income=round(pay, 2), uc_minimum_income_floor_gross=round(pay, 2))
        if kind == 2: p.update(is_full_year_category_a_director=True)
        if kind in (3, 4): p.update(self_employment_income=round(float(rng.choice([rng.uniform(-5000, 15000), rng.uniform(10000, 60000), rng.uniform(45000, 150000), 12570, 50270])), 2))
        people.append(p)
    return people

def test_no_reform():
    years = list(range(2015, 2031)); main = main_tree(); lines = []; jobs = [(t, y, draw(y)) for y in years for t in (ROOT, main)]
    with ThreadPoolExecutor(4) as pool: got = list(pool.map(lambda j: run(j[0], WORKER, [j[1], j[2], {}, NAMES]), jobs))
    for i, y in enumerate(years):
        n, o = got[2 * i], got[2 * i + 1]
        moves = {k: int(sum(a != b for a, b in zip(n[k], o[k]))) for k in NAMES}
        crossed = any(m[1] < m[0] or m[3] < m[2] for m in n["limits"])
        lines.append(f"{y}: people 500, results that move {sum(moves.values())} {({k: v for k, v in moves.items() if v})}; crossed {crossed}; PT/UEL {n['limits'][6][0]:.2f}/{n['limits'][6][1]:.2f} LPL/UPL {n['limits'][6][2]:.0f}/{n['limits'][6][3]:.0f}; limits same {n['limits'] == o['limits']}; with class 1 {sum(x > 0 for x in n['ni_class_1_employee'])} class 4 {sum(x > 0 for x in n['ni_class_4'])}")
    raise AssertionError("\n" + "\n".join(lines))

def test_made_up_reforms():
    reforms = {"UEL nil": {S + "[2].threshold": 0}, "PT 300, UEL 150 a week": {S + "[1].threshold": 300, S + "[2].threshold": 150}, "PT 241.73, UEL 200": {S + "[2].threshold": 200},
               "PT 300 alone, not crossed": {S + "[1].threshold": 300}, "PT 10 million": {S + "[1].threshold": 1e7}}
    pays = [0, 6000, 9000, 10400, 11000, 12000, 12572, 12576, 12580, 14000, 15600, 15700, 20000, 30000, 50000, 60000, 150000]
    lines = []
    for y in (2021, 2022, 2026):
        months = [f"{y}-{m:02d}" for m in range(1, 13)]
        people = [dict(age=35, employment_income=p) for p in pays] + [dict(age=35, employment_income=p, is_full_year_category_a_director=True) for p in pays]
        uneven = [[3000] * 6 + [500] * 6, [0] * 11 + [30000], [900] * 11 + [6000], [1047, 1049] * 6]
        people += [dict(age=35, ni_class_1_income={m: v for m, v in zip(months, u)}) for u in uneven]
        for name, r in reforms.items():
            if y == 2022 and S + "[2].threshold" in r and r[S + "[2].threshold"] == 0: pass
            try: n, o = (run(t, WORKER, [y, people, r, ["ni_class_1_employee", "ni_class_1_employee_primary", "ni_class_1_employee_additional"]]) for t in (ROOT, main_tree()))
            except AssertionError as e: lines.append(f"{y} {name}: stops: {str(e)[-160:]!r}"); continue
            L = n["limits"]
            PTM = {2021: [797] * 12, 2022: [823] * 3 + [1048] * 9, 2026: [1048] * 12}[y]
            custom = S + "[1].threshold" in r
            PTY = {2021: 9568, 2022: 11908, 2026: 12570}[y]
            def period(pay, pt, uel, a, b): return 0 if pay <= pt else a * max(min(pay, uel) - pt, 0) + b * (pay - max(uel, 0)) if uel >= pt else (b * (pay - uel) if pay > pt else 0)
            hand = []
            for i, p in enumerate(people):
                if i < len(pays): v = [p["employment_income"] / 12] * 12
                elif i < 2 * len(pays): v = None
                else: v = uneven[i - 2 * len(pays)]
                if v is None:
                    pt = L[6][0] * 52 if custom else PTY; hand.append(period(p["employment_income"], pt, L[6][1] * 52, sum(l[4] for l in L) / 12, sum(l[5] for l in L) / 12))
                else: hand.append(sum(period(x, L[m][0] * 52 / 12 if custom else PTM[m], L[m][1] * 52 / 12, L[m][4], L[m][5]) for m, x in enumerate(v)))
            k = "ni_class_1_employee"
            for group, s in (("employees", slice(0, len(pays))), ("directors", slice(len(pays), 2 * len(pays))), ("uneven pay", slice(2 * len(pays), None))):
                e_new = [abs(a - h) for a, h in zip(n[k][s], hand[s])]; e_old = [abs(a - h) for a, h in zip(o[k][s], hand[s])]
                worse = [(round(o[k][s][i], 2), round(n[k][s][i], 2), round(hand[s][i], 2)) for i in range(len(e_new)) if e_new[i] > e_old[i] + .02]
                lines.append(f"{y} {name}, {group}: largest error main {max(e_old):.2f} now {max(e_new):.2f}; further from hand {len(worse)} (main, now, hand) {worse[:3]}")
    raise AssertionError("\n" + "\n".join(lines))
