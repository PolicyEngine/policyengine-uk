"""Throwaway table: people alike, main beside this branch, against amounts worked by hand."""
import json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

BASE = "6c0385914294ec17b1383a657db6980a1acd464f"
ROOT = Path(__file__).resolve().parents[2]
WORKER = r'''
import json, sys
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation
assert policyengine_uk.__file__.startswith(sys.argv[3]), policyengine_uk.__file__
kind, year = sys.argv[1], int(sys.argv[2])
homes = []  # (tag, region, families, names in listing order)
def add(tag, region, fams, order): homes.append((tag, region, fams, order))
if kind == "winter":
    late, early, third = year * 10000 - 800000 + 928, year * 10000 - 800000 + 927, year * 10000 - 800000 + 501
    if year != 2026: late, early = {2022: (19420926, 19420925), 2023: (19430925, 19430924), 2025: (19450922, 19450921)}[year]
    for r in ("WALES", "SCOTLAND", "NORTHERN_IRELAND"):
        for order in ("LEC", "ELC", "CLE"):
            for rep in ("L", "E", "LE"):
                for inc in (25000, 35000, 50000):
                    p = {n: {"age": 80, "date_of_birth": d, "pension_credit_reported": 500 if n in rep else 0, "is_claimant_or_partner": True} for n, d in (("L", late), ("E", early))}
                    c = {"C": {"age": 80, "date_of_birth": third, "is_claimant_or_partner": True, "private_pension_income": inc}}
                    add(["winter", r, order, rep, inc], r, [p, c], order)
    names = ["winter_fuel_payment", "pension_age_winter_heating_payment", "winter_fuel_payment_charge", "household_net_income"]
else:
    for order in ("ABK", "BAK"):
        for head in ("A", "B", None):
            h = lambda n: {} if head is None else {"is_benunit_head": n == head}
            for ages in ((18, 18), (17, 17), (19, 19), (19, 20), (18, 19)):
                for cb in ("A", "B", None):
                    p = {n: {"age": a, "current_education": "UPPER_SECONDARY", "is_parent": True, "is_claimant_or_partner": True, "child_benefit_reported": 1400 if n == cb else 0, **h(n)} for n, a in zip("AB", ages)}
                    p["K"] = {"age": 1, "is_claimant_or_partner": False, "childcare_expenses": 5200, **({} if head is None else {"is_benunit_head": False})}
                    add(["care", order, head, ages, cb], "NORTH_WEST", [p], order)
            for seen in ((None, None), (0, 0), (19000, 19000), (19000, None), (None, 19000), (0, 19000), (25000, None), (25000, 25000)):
                for cost in (5200, 30000):
                    p = {n: {"age": 30, "current_education": "TERTIARY", "childcare_grant_full_time_student": True, "is_parent": True, "is_claimant_or_partner": True, **({} if s is None else {"childcare_grant_assessed_dependants_income": s}), **h(n)} for n, s in zip("AB", seen)}
                    for n, s in zip("AB", seen):
                        if s is None: p[n]["childcare_grant_assessed_dependants_income"] = -1
                    p["K"] = {"age": 4, "is_claimant_or_partner": False, "childcare_expenses": cost, **({} if head is None else {"is_benunit_head": False})}
                    add(["grant", order, head, seen, cost], "NORTH_WEST", [p], order)
            for r in ("WALES", "SCOTLAND"):
                for inc in ((8000, 8000), (8000, 8000.01), (8000, 7999.99)):
                    for ages in ((73, 73), (73, 70)):
                        p = {n: {"age": a, "is_claimant_or_partner": True, "private_pension_income": i, "dividend_income": 12000, **h(n)} for n, i, a in zip("AB", inc, ages)}
                        add(["marriage", order, head, inc, ages, r], r, [p], order[:2])
            for ages in ((40, 40, 40), (18, 18, 17), (18, 19, 17), (40, 50, 60)):
                for inc in ((0, 0, 0), (0, 0, 70000)):
                    p = {n: {"age": a, "capital_gains_before_response": 10000, "employment_income": i, "is_claimant_or_partner": True, **h(n)} for n, i, a in zip("AB", inc, ages)}
                    c = {"K": {"age": ages[2], "capital_gains_before_response": 10000, "employment_income": inc[2], "is_claimant_or_partner": True, **({} if head is None else {"is_benunit_head": True})}}
                    add(["gains", order, head, ages, inc], "WALES", [p, c], order)
    names = ["care_to_learn", "childcare_grant", "income_tax", "capital_gains_tax", "adult_index_cg", "marginal_tax_rate_on_capital_gains", "universal_credit", "household_net_income"]
sit = {"people": {}, "benunits": {}, "households": {}}; rows = []
for i, (tag, region, fams, order) in enumerate(homes):
    where = {n: f for f, fam in enumerate(fams) for n in fam}
    for n in order: sit["people"][f"{i}{n}"] = {k: {year: v} for k, v in fams[where[n]][n].items()}; rows.append((i, n))
    for f, fam in enumerate(fams): sit["benunits"][f"{i}_{f}"] = {"members": [f"{i}{n}" for n in order if where[n] == f]}
    sit["households"][f"h{i}"] = {"members": [f"{i}{n}" for n in order], "region": {year: region}}
sim = Simulation(situation=sit); out = [dict() for _ in homes]
for v in names:
    if sim.tax_benefit_system.variables[v].entity.key == "person":
        for (i, n), x in zip(rows, np.asarray(sim.calculate(v, year)).tolist()): out[i].setdefault(v, {})[n] = round(float(x), 4)
    else:
        for i, x in enumerate(np.asarray(sim.calculate(v, year, map_to="household")).tolist()): out[i][v] = round(float(x), 2)
json.dump([[h[0], o] for h, o in zip(homes, out)], open(sys.argv[4], "w"))
'''


def test_table():
    tmp = Path(tempfile.mkdtemp())
    subprocess.run(["git", "fetch", "--depth", "1", "origin", BASE], cwd=ROOT, check=True)
    subprocess.run(["git", "worktree", "add", "--detach", str(tmp / "main"), BASE], cwd=ROOT, check=True)
    found = {"main": tmp / "main", "now": ROOT}
    (tmp / "w.py").write_text(WORKER)
    jobs = [("winter", y, t) for y in (2022, 2023, 2025, 2026) for t in found] + [("ties", y, t) for y in range(2015, 2031) for t in found]

    def work(job):
        k, y, t = job; o = tmp / f"{k}{y}{t}.json"
        r = subprocess.run([sys.executable, str(tmp / "w.py"), k, str(y), str(found[t]), str(o)], cwd=tmp, env={**os.environ, "PYTHONPATH": str(found[t]), "OMP_NUM_THREADS": "1"}, capture_output=True, text=True)
        assert r.returncode == 0, (job, r.stderr[-1500:])
        return json.loads(o.read_text())

    with ThreadPoolExecutor(4) as pool:
        got = dict(zip(jobs, pool.map(work, jobs)))
    T = []
    # Hand amounts: (couple's payee, third resident if the payee reached 80 in time, third resident if not)
    HAND = {(2022, "W"): (300, 150, 200), (2023, "W"): (300, 150, 200), (2025, "W"): (300, 150, 200), (2026, "W"): (300, 150, 200), (2025, "S"): (305.10, 152.55, 203.40), (2026, "S"): (316.70, 158.35, 211.15)}
    for y in (2022, 2023, 2025, 2026):
        a, b = got["winter", y, "main"], got["winter", y, "now"]; c = {}
        for (tag, m), (_, n) in zip(a, b):
            _, r, order, rep, inc = tag
            pay = HAND[y, "S" if r == "SCOTLAND" and y >= 2024 else "W"]
            val = [{k: round(o["winter_fuel_payment"][k] + o["pension_age_winter_heating_payment"][k], 2) for k in "LEC"} for o in (m, n)]
            law = {"L": {"L": pay[0], "E": 0, "C": pay[2]}, "E": {"L": 0, "E": pay[0], "C": pay[1]}}
            first = order.replace("C", "")[0]
            for payee in rep:
                err = [sum(abs(v[k] - law[payee][k]) for k in "LEC") for v in val]
                tot = [abs(sum(v.values()) - sum(law[payee].values())) for v in val]
                word = lambda e: "nearer" if e[1] < e[0] - .01 else "further" if e[1] > e[0] + .01 else "right in both" if e[0] < .01 else "wrong in both alike"
                key = f"reports {rep}, paid {payee}, first {first}: persons {word(err)}, home total {word(tot)}"
                c[key] = c.get(key, 0) + 1
            if y == 2026 and order == "LEC" and inc != 35000 and r != "NORTHERN_IRELAND":
                T.append(f"{tag} main {val[0]} charge {m['winter_fuel_payment_charge']['C']} net {m['household_net_income']} | now {val[1]} charge {n['winter_fuel_payment_charge']['C']} net {n['household_net_income']}")
            d = round(n["household_net_income"] - m["household_net_income"], 2)
            if len(rep) == 2: c[f"net moves by {d} (third {inc}, first {first})"] = c.get(f"net moves by {d} (third {inc}, first {first})", 0) + 1
        T += [f"winter {y}: {k}: {v}" for k, v in sorted(c.items())]
    for y in range(2015, 2031):
        c = {}
        for (tag, m), (_, n) in zip(got["ties", y, "main"], got["ties", y, "now"]):
            k = tag[0]; v = {"care": "care_to_learn", "grant": "childcare_grant", "marriage": "income_tax", "gains": "marginal_tax_rate_on_capital_gains"}[k]
            add = lambda s: c.__setitem__((k, s), c.get((k, s), 0) + 1)
            add("homes")
            if any(abs(m[v][q] - n[v][q]) > .006 for q in m[v]): add("person moves")
            if k != "gains" and abs(sum(m[v].values()) - sum(n[v].values())) > .011: add("FAMILY TOTAL MOVES")
            if any(abs(m[q] - n[q]) > .02 for q in ("household_net_income", "universal_credit")): add("NET OR UC MOVES")
            if m["capital_gains_tax"] != n["capital_gains_tax"]: add("GAINS TAX MOVES")
            if k == "grant" and tag[3][0] != tag[3][1] and m[v] != n[v]: add("UNLIKE ASSESSMENTS MOVE")
            if k == "marriage" and tag[3][0] != tag[3][1] and m[v] != n[v]: add("A PENNY APART MOVES")
            if k == "gains" and y == 2026:
                rate = {q: .18 if i == 0 else .24 for q, i in zip("ABK", tag[4])}
                law = {q: rate[q] for q in "ABK"}
                e = [sum(abs(o[v][q] - law[q]) for q in "ABK") for o in (m, n)]
                add("home's rates " + ("nearer" if e[1] < e[0] - .001 else "further" if e[1] > e[0] + .001 else "as far as before"))
            if k == "care" and y == 2026 and tag[3] == [18, 18] and tag[4]:
                e = [abs(o[v][tag[4]] - 5200) for o in (m, n)]
                add(f"Child Benefit parent paid: main {e[0] < .01}, now {e[1] < .01}, head {'reports it' if tag[2] == tag[4] else 'the other' if tag[2] else 'not said'}")
            if y == 2026 and tag[1] == "ABK" and tag[2] == "B" and ((k == "care" and tag[3] == [18, 18]) or (k == "grant" and tag[4] == 5200 and tag[3] == [None, None]) or (k == "marriage" and tag[3] == [8000, 8000] and tag[4] == [73, 73]) or (k == "gains" and tag[3] == [40, 40, 40])):
                T.append(f"{tag} {v} main {m[v]} now {n[v]} net {m['household_net_income']} / {n['household_net_income']}")
        T.append(f"ties {y}: " + "; ".join(f"{a} {b} {x}" for (a, b), x in sorted(c.items())))
    pytest.fail("\n".join(T), pytrace=False)
