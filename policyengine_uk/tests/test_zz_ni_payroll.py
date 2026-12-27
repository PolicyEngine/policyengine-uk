import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from zz_side_lib import ROOT, main_tree, run

WORKER = r'''
import json, sys
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation
assert policyengine_uk.__file__.startswith(sys.argv[3]), policyengine_uk.__file__
result = []
for year, rows, kind, reform in json.load(open(sys.argv[1])):
    names = [f"p{i}" for i in range(len(rows))]
    extra = {"is_full_year_category_a_director": {year: True}} if kind == "directors" else {}
    pay = {} if kind == "payroll" else None
    sit = {"people": {n: {"age": {year: 35}, **extra, **({} if kind == "payroll" else {"employment_income": {year: r}})} for n, r in zip(names, rows)}, "benunits": {n: {"members": [n]} for n in names}, "households": {n: {"members": [n]} for n in names}}
    try:
        sim = Simulation(situation=sit, **(dict(reform={k: {"2015-01-01.2031-12-31": v} for k, v in reform.items()}) if reform else {}))
        if kind == "payroll":
            for m in range(12): sim.set_input("ni_class_1_income", f"{year}-{m + 1:02d}", np.array([r[m] for r in rows], dtype=float))
        result.append(np.asarray(sim.calculate("ni_class_1_employee", year), dtype=float).round(2).tolist())
    except Exception as e: result.append(repr(e)[:80])
json.dump(result, open(sys.argv[2], "w"))
'''
S = "gov.hmrc.national_insurance.class_1.employee_scale"

def test_payroll():
    reforms = {"none": ({}, None, None), "UEL nil": ({S + "[2].threshold": 0}, None, 0), "PT 300, UEL 150": ({S + "[1].threshold": 300, S + "[2].threshold": 150}, 300, 150), "PT 241.73.., UEL 100": ({S + "[2].threshold": 100}, None, 100)}
    pays = [0, 6000, 9000, 9600, 10400, 11000, 12000, 12571, 12576, 12580, 14000, 15600, 15700, 20000, 30000, 60000, 150000]
    rows = [[3000] * 6 + [500] * 6, [0] * 11 + [30000], [900] * 11 + [6000], [1047, 1049] * 6, [0, 2000] * 6]
    jobs, meta = [], []
    for y in (2021, 2022, 2026):
        for name, (r, pt, uel) in reforms.items():
            for kind, data in (("employees", pays), ("directors", pays), ("payroll", rows)): jobs.append([y, data, kind, r]); meta.append((y, name, kind, data, pt, uel))
    with ThreadPoolExecutor(2) as pool: new, old = pool.map(lambda t: run(t, WORKER, jobs), (ROOT, main_tree()))
    lines = []
    for (y, name, kind, data, pt, uel), n, o in zip(meta, new, old):
        if isinstance(n, str) or isinstance(o, str): lines.append(f"{y} {name} {kind}: stops, now {n if isinstance(n, str) else 'ok'}; main {o if isinstance(o, str) else 'ok'}"); continue
        moves = sum(abs(a - b) > .005 for a, b in zip(n, o))
        if name == "none": lines.append(f"{y} no reform {kind}: moves {moves}"); continue
        M = {2021: [797] * 12, 2022: [1048] * 3 + [823] * 3 + [1048] * 6, 2026: [1048] * 12}[y]; A = {2021: 9568, 2022: 11908, 2026: 12570}[y]
        add = [.02] * 12 if y != 2022 else [.02] * 3 + [.0325] * 7 + [.02] * 2
        month = [pt * 52 / 12] * 12 if pt else M; annual = pt * 52 if pt else A
        # Every limit here lies below the threshold, so only the additional rate is due.
        due = lambda x, t, u, b: b * (x - u) if x > t else 0
        if kind == "directors": hand = [due(x, annual, uel * 52, sum(add) / 12) for x in data]
        else: hand = [sum(due(x, month[m], uel * 52 / 12, add[m]) for m, x in enumerate(v)) for v in (data if kind == "payroll" else [[x / 12] * 12 for x in data])]
        en, eo = [abs(a - h) for a, h in zip(n, hand)], [abs(a - h) for a, h in zip(o, hand)]
        w = [(data[i] if kind != "payroll" else i, o[i], n[i], round(hand[i], 2)) for i in range(len(hand)) if en[i] > eo[i] + .02]
        lines.append(f"{y} {name} {kind}: largest error main {max(eo):.2f} now {max(en):.2f}; moves {moves}; further {len(w)} {w[:3]}")
    raise AssertionError("\n" + "\n".join(lines))
