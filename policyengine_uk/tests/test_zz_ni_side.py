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
result = []
for year, people, reform, names in json.load(open(sys.argv[1])):
    sit = {"people": {}, "benunits": {}, "households": {}}
    for i, p in enumerate(people):
        sit["people"][f"p{i}"] = {k: (v if isinstance(v, dict) else {year: v}) for k, v in p.items()}
        sit["benunits"][f"p{i}"] = {"members": [f"p{i}"]}; sit["households"][f"p{i}"] = {"members": [f"p{i}"]}
    kw = dict(reform={k: {"2015-01-01.2031-12-31": v} for k, v in reform.items()}) if reform else {}
    try:
        sim = Simulation(situation=sit, **kw)
        out = {n: np.asarray(sim.calculate(n, year), dtype=float).tolist() for n in names}
        br = sim.tax_benefit_system.parameters.gov.hmrc.national_insurance.class_1.employee_scale.brackets
        out["limits"] = [float(br[1].threshold(f"{year}-07-15")), float(br[2].threshold(f"{year}-07-15"))]
    except Exception as e: out = {"error": repr(e)[:150]}
    result.append(out)
json.dump(result, open(sys.argv[2], "w"))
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


def test_made_up_reforms():
    reforms = {"UEL nil": {S + "[2].threshold": 0}, "PT 300, UEL 150 a week": {S + "[1].threshold": 300, S + "[2].threshold": 150}, "UEL 200": {S + "[2].threshold": 200},
               "PT 300 alone, not crossed": {S + "[1].threshold": 300}, "PT 10 million": {S + "[1].threshold": 1e7}}
    pays = [0, 6000, 9000, 10400, 11000, 12000, 12571, 12576, 12580, 14000, 15600, 15700, 20000, 30000, 50000, 60000, 150000]
    lines = []; k = "ni_class_1_employee"; jobs = []
    def go(jobs):
        with ThreadPoolExecutor(2) as pool: return list(pool.map(lambda t: run(t, WORKER, jobs), (ROOT, main_tree())))
    for collect in (True, False):
      if not collect: got = go(jobs); at = 0
      for y in (2021, 2022, 2026):
          months = [f"{y}-{m:02d}" for m in range(1, 13)]
          PTM = {2021: [797] * 12, 2022: [1048] * 3 + [823] * 3 + [1048] * 6, 2026: [1048] * 12}[y]
          PTY = {2021: 9568, 2022: 11908, 2026: 12570}[y]
          ADD = [.02] * 12 if y != 2022 else [.02] * 3 + [.0325] * 7 + [.02] * 2
          MAIN = {2021: .12, 2022: .1273, 2026: .08}[y]
          uneven = [[3000] * 6 + [500] * 6, [0] * 11 + [30000], [900] * 11 + [6000], [1047, 1049] * 6]
          sets = {"employees": [dict(age=35, employment_income=q) for q in pays], "directors": [dict(age=35, employment_income=q, is_full_year_category_a_director=True) for q in pays],
                  "uneven monthly pay": [dict(age=35, ni_class_1_income={m: v for m, v in zip(months, u)}) for u in uneven]}
          for name, r in reforms.items():
              custom = S + "[1].threshold" in r
              for group, people in sets.items():
                  if collect: jobs.append([y, people, r, [k]]); continue
                  n, o = got[0][at], got[1][at]; at += 1
                  if "error" in n or "error" in o: lines.append(f"{y} {name}, {group}: stops: now {n.get('error')} main {o.get('error')}"); continue
                  pt, uel = n["limits"]
                  def due(pay, pt, uel, a, b): return 0 if pay <= pt else a * max(min(pay, uel) - pt, 0) + b * max(pay - uel, 0)
                  if group == "directors": hand = [due(q, pt * 52 if custom else PTY, uel * 52, MAIN, sum(ADD) / 12) for q in pays]
                  else: hand = [sum(due(x, pt * 52 / 12 if custom else PTM[m], uel * 52 / 12, MAIN, ADD[m]) for m, x in enumerate(v)) for v in (uneven if group[0] == "u" else [[q / 12] * 12 for q in pays])]
                  e_new = [abs(a - h) for a, h in zip(n[k], hand)]; e_old = [abs(a - h) for a, h in zip(o[k], hand)]
                  worse = [(round(o[k][i], 2), round(n[k][i], 2), round(hand[i], 2)) for i in range(len(hand)) if e_new[i] > e_old[i] + .02]
                  lines.append(f"{y} {name} ({pt},{uel}), {group}: largest error main {max(e_old):.2f} now {max(e_new):.2f}; moves {sum(abs(a - b) > .005 for a, b in zip(n[k], o[k]))}; further {len(worse)} (main, now, hand) {worse[:3]}")
    raise AssertionError("\n" + "\n".join(lines))

def test_no_reform_early():
    years = [2015, 2016, 2017]; jobs = [[y, draw(y), {}, NAMES] for y in years]; lines = []
    with ThreadPoolExecutor(2) as pool: new, old = pool.map(lambda t: run(t, WORKER, jobs), (ROOT, main_tree()))
    for y, a, b in zip(years, new, old): lines.append(f"{y}: 500 people, results that move {sum(int(p != q) for k in NAMES for p, q in zip(a[k], b[k]))}, limits {a['limits']}")
    raise AssertionError("\n" + "\n".join(lines))
