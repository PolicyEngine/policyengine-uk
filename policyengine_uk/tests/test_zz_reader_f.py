"""Throwaway table for a review: not for merging."""
import json
import os
import random
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
MAIN = "3e1d734e204a40e327b9eda004c1a53c8058f0fa"
NATIONS = ["LONDON", "NORTH_WEST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
PERSON = ["adjusted_net_income", "net_income", "allowances", "personal_allowance", "earned_taxable_income",
          "income_tax", "income_tax_before_winter_fuel_payment_charge", "CB_HITC", "marriage_allowance",
          "student_loan_repayment", "student_loan_interest_rate", "pension_annual_allowance",
          "pension_annual_allowance_adjusted_income", "pension_annual_allowance_threshold_income",
          "personal_pension_contributions_tax", "trade_loss_relief_against_general_income", "capital_gains_tax",
          "property_finance_costs_relieved", "tax_free_childcare_meets_income_requirements",
          "extended_childcare_entitlement_meets_income_requirements", "tax_free_childcare"]
BEN = ["child_benefit", "universal_credit", "pension_credit", "housing_benefit", "extended_childcare_entitlement"]
HH = ["council_tax_reduction", "household_net_income", "gov_balance"]


def worker(src, dst):
    import numpy as np
    from policyengine_uk import Simulation
    import policyengine_uk

    out = {"file": policyengine_uk.__file__, "results": []}
    for sc in json.loads(Path(src).read_text()):
        y = sc["year"]
        people, bens, hhs = {}, {}, {}
        for h, home in enumerate(sc["homes"]):
            hm = []
            for b, ben in enumerate(home["bens"]):
                m = []
                for i, p in enumerate(ben["people"]):
                    n = f"p{h}_{b}_{i}"
                    m.append(n)
                    people[n] = {k: {y: v} for k, v in p.items()}
                bens[f"b{h}_{b}"] = {"members": m, **{k: {y: v} for k, v in ben["inputs"].items()}}
                hm += m
            hhs[f"h{h}"] = {"members": hm, "region": {y: home["region"]}, **{k: {y: v} for k, v in home.get("inputs", {}).items()}}
        kw = {"reform": sc["reform"]} if sc.get("reform") else {}
        sim = Simulation(situation={"people": people, "benunits": bens, "households": hhs}, **kw)
        res = {}
        for v in sc["outs"]:
            a = np.asarray(sim.calculate(v, y))
            res[v] = [float(x) for x in a]
        out["results"].append(res)
    Path(dst).write_text(json.dumps(out))


if __name__ == "__main__":
    worker(sys.argv[1], sys.argv[2])
    sys.exit()

import pytest  # noqa: E402


def run(root, scenarios, tmp, name):
    src, dst = tmp / f"{name}.in", tmp / f"{name}.out"
    src.write_text(json.dumps(scenarios))
    script = tmp / "zz_worker.py"
    script.write_text(HERE.read_text())
    r = subprocess.run([sys.executable, str(script), str(src), str(dst)], cwd=root,
                       env={**os.environ, "PYTHONPATH": str(root)}, capture_output=True, text=True)
    if r.returncode:
        pytest.fail(f"{name} worker: " + r.stderr[-1500:])
    o = json.loads(dst.read_text())
    assert Path(o["file"]).resolve().is_relative_to(Path(root).resolve()), o["file"]
    return o["results"]


@pytest.fixture(scope="session")
def main_root(tmp_path_factory):
    d = tmp_path_factory.mktemp("main")
    for c in (["init", "-q"], ["fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", MAIN],
              ["checkout", "-q", "FETCH_HEAD"]):
        subprocess.run(["git", *c], cwd=d, check=True)
    return d


ZERO = dict(employment_income=0.0, self_employment_income=0.0, savings_interest_income=0.0, dividend_income=0.0,
            property_income=0.0, property_finance_costs=0.0, state_pension_reported=0.0, private_pension_income=0.0,
            trading_loss=0.0, gift_aid=0.0, charitable_investment_gifts=0.0, employee_pension_contributions=0.0,
            personal_pension_contributions=0.0, employer_pension_contributions=0.0,
            pension_contributions_via_salary_sacrifice=0.0, capital_gains=0.0, student_loan_plan="NONE",
            childcare_expenses=0.0)


def child(age):
    return dict(ZERO, age=age)


def adult(r, rich=False, old=False):
    a = dict(ZERO, age=r.choice([68, 74, 77, 81]) if old else r.choice([19, 24, 29, 35, 50, 64]))
    if r.random() < 0.8 and not old or r.random() < 0.15:
        a["employment_income"] = float(r.choice([0, 1, 5000, 12570, 20000, 40000, 50270, 50271, 55000, 60000, 62000, 80000, 99999,
                                                 100000, 100001, 110000, 125140, 130000, 160000, 205000, 250000, 290000, 350000]))
    if r.random() < 0.2:
        a["self_employment_income"] = float(r.choice([-3000, 900, 9000, 30000, 120000]))
    if r.random() < 0.3:
        a["savings_interest_income"] = float(r.choice([-50, 400, 3000, 6000, 40000]))
    if r.random() < 0.3:
        a["dividend_income"] = float(r.choice([500, 2000, 15000, 90000]))
    if r.random() < 0.2:
        a["property_income"] = float(r.choice([-2000, 900, 9000, 45000]))
        a["property_finance_costs"] = float(r.choice([0, 3000, 12000]))
    if old:
        a["state_pension_reported"] = float(r.choice([0, 6000, 9500]))
        a["private_pension_income"] = float(r.choice([0, 1500, 20000, 45000, 105000]))
    if r.random() < 0.1:
        a["trading_loss"] = float(r.choice([2000, 30000, 70000]))
    if r.random() < 0.15:
        a["gift_aid"] = float(r.choice([80, 1000, 8000]))
    if r.random() < 0.2:
        a["employee_pension_contributions"] = float(r.choice([500, 5000, 30000]))
    if r.random() < 0.15:
        a["personal_pension_contributions"] = float(r.choice([500, 3600, 20000]))
    if r.random() < 0.2:
        a["employer_pension_contributions"] = float(r.choice([2000, 30000, 70000]))
    if r.random() < 0.1:
        a["pension_contributions_via_salary_sacrifice"] = float(r.choice([1000, 15000]))
    if r.random() < 0.08:
        a["capital_gains"] = float(r.choice([5000, 60000]))
    if r.random() < 0.2:
        a["student_loan_plan"] = r.choice(["PLAN_1", "PLAN_2", "PLAN_4", "POSTGRADUATE"])
    if r.random() < 0.5:
        a["charitable_investment_gifts"] = float(r.choice([-5000, 100, 1000, 2000, 5000, 10000, 10001, 25140, 40000, 100000, 500000]))
    return a


def home(r):
    bens = []
    for _ in range(r.choice([1, 1, 1, 2])):
        old = r.random() < 0.2
        n = r.choice([1, 2, 2])
        ps = [adult(r, old=old) for _ in range(n)]
        for _ in range(0 if old else r.choice([0, 0, 1, 2])):
            c = child(r.choice([0, 2, 4, 9, 15]))
            c["childcare_expenses"] = float(r.choice([0, 6000]))
            ps.append(c)
        bens.append(dict(people=ps, inputs=dict(is_married=n == 2 and r.random() < 0.7, would_claim_child_benefit=r.random() < 0.9,
                                                child_benefit_opts_out=r.random() < 0.3)))
    return dict(region=r.choice(NATIONS), bens=bens)


REFORMS = {
    "none": None,
    "taper70k": lambda y: {"gov.hmrc.income_tax.allowances.personal_allowance.maximum_ANI": {f"{y}-01-01.{y}-12-31": 70000}},
    "split": lambda y: {"gov.contrib.cps.marriage_tax_reforms.marriage_neutral_it.neutralise_income_tax": {f"{y}-01-01.{y}-12-31": True}},
    "expandedMA": lambda y: {"gov.contrib.cps.marriage_tax_reforms.expanded_ma.ma_rate": {f"{y}-01-01.{y}-12-31": 1},
                             "gov.contrib.cps.marriage_tax_reforms.expanded_ma.remove_income_condition": {f"{y}-01-01.{y}-12-31": True}},
}


def walk(sc):
    """index -> person rows, ben rows, home rows"""
    P, B = [], []
    for h, hm in enumerate(sc["homes"]):
        for b, ben in enumerate(hm["bens"]):
            for p in ben["people"]:
                P.append((h, len(B), p))
            B.append(h)
    return P, B


def short(p):
    return {k[:16]: v for k, v in p.items() if v not in (0, 0.0, "NONE")}


def compare(scenarios, a, b):
    lines = []
    for sc, m, n in zip(scenarios, a, b):
        P, B = walk(sc)
        N = len(sc["homes"])
        gift = [False] * N
        for h, _, p in P:
            gift[h] |= p["charitable_investment_gifts"] != 0
        moved, by = set(), Counter()
        ext = {}
        for v in sc["outs"]:
            for i, (x, z) in enumerate(zip(m[v], n[v])):
                if abs(x - z) > 0.011 * max(1, abs(x) / 65536):
                    h = P[i][0] if v in PERSON else B[i] if v in BEN else i
                    moved.add(h)
                    by[v] += 1
                    lo, hi = ext.get(v, (0, 0))
                    ext[v] = (min(lo, z - x), max(hi, z - x))
        d = [z - x for x, z in zip(m["household_net_income"], n["household_net_income"])]
        gain = [x for x in d if x > 0.05]
        loss = [(x, h) for h, x in enumerate(d) if x < -0.05]
        lines.append(f"{sc['name']}: homes {N}, moved {len(moved)}, moved without gift {sum(not gift[h] for h in moved)}, "
                     f"gain {len(gain)} max {max(gain, default=0):.2f}, lose {len(loss)} most {min(loss, default=(0,))[0]:.2f}")
        lines.append("   " + " ".join(f"{v[:22]}:{by[v]}[{ext[v][0]:.0f},{ext[v][1]:.0f}]" for v in by))
        for x, h in sorted(loss)[:3]:
            hm = sc["homes"][h]
            lines.append(f"   LOSER {x:.2f} {hm['region'][:5]} " + " | ".join(
                f"{ben['inputs']} " + " + ".join(str(short(p)) for p in ben["people"]) for ben in hm["bens"]).replace("'", "")[:1000])
            idx = [i for i, q in enumerate(P) if q[0] == h]
            lines.append("      " + "; ".join(f"{v[:20]} {[round(m[v][i], 2) for i in idx]}->{[round(n[v][i], 2) for i in idx]}" for v in PERSON
                                              if any(abs(m[v][i] - n[v][i]) > 0.02 for i in idx)))
    return lines


def chop(lines):
    out = []
    for x in lines:
        while x:
            out.append(x[:380])
            x = x[380:]
    return "\n".join(out)



AA = {**{y: (150000, 110000, 40000, 10000) for y in range(2016, 2020)}, **{y: (240000, 200000, 40000, 4000) for y in range(2020, 2023)},
      **{y: (260000, 200000, 60000, 10000) for y in range(2023, 2031)}}


def law(p, y):
    """FA 2004 s.228ZA by hand from ITA 2007 s.23 Steps 1 and 2, ss.24A, 25, 58, 431 and 434."""
    total = p["employment_income"] + p["savings_interest_income"] + p["dividend_income"]
    ep, ras = p["employee_pension_contributions"], p["personal_pension_contributions"]
    er, ss = p["employer_pension_contributions"], p["pension_contributions_via_salary_sacrifice"]
    left = total - ep
    left -= min(p["trading_loss"], max(50000, 0.25 * (left - ras)), left)
    before = left
    left -= min(max(0, p["charitable_investment_gifts"]), left)
    adjusted, threshold = left + ep + er + ss, left + ss - ras
    limit, test, full, least = AA[y]
    aa = full
    if adjusted > limit and threshold > test:
        aa = max(least, full - (adjusted - limit) // 2)
    return dict(pension_annual_allowance_adjusted_income=adjusted, pension_annual_allowance_threshold_income=threshold,
                pension_annual_allowance=aa, adjusted_net_income=left - 1.25 * p["gift_aid"] - ras), before


def rich(r, y):
    limit, test, full, least = AA[y]
    a = dict(ZERO, age=r.choice([35, 50, 64]))
    a["employment_income"] = float(r.choice([test - 5000, test, test + 1, limit, limit + 1, limit + 30000, limit + 90000, 400000, 60000]))
    a["savings_interest_income"] = float(r.choice([0, 0, 0, 3000, 40000]))
    a["dividend_income"] = float(r.choice([0, 0, 0, 15000, 90000]))
    a["trading_loss"] = float(r.choice([0, 0, 0, 0, 20000, 49000, 90000]))
    a["employee_pension_contributions"] = float(r.choice([0, 0, 5000, 40000]))
    a["personal_pension_contributions"] = float(r.choice([0, 0, 3600, 16000]))
    a["employer_pension_contributions"] = float(r.choice([0, 10000, 45000]))
    a["pension_contributions_via_salary_sacrifice"] = float(r.choice([0, 0, 1500, 12000]))
    a["gift_aid"] = float(r.choice([0, 0, 0, 1000]))
    _, before = law(a, y)
    ep, ras = a["employee_pension_contributions"], a["personal_pension_contributions"]
    er, ss = a["employer_pension_contributions"], a["pension_contributions_via_salary_sacrifice"]
    exact = [before + ep + er + ss - limit, before + ss - ras - test]
    g = r.choice([0, -20000, 100, 10000, 30000, 80000, 700000, exact[0], exact[0] - 1, exact[0] - 2, exact[1], exact[1] - 1, before, before + 1])
    a["charitable_investment_gifts"] = float(g)
    return a


@pytest.mark.parametrize("years", [range(2016, 2024), range(2024, 2031)])
def test_law_taper(years, main_root, tmp_path):
    r = random.Random(f"aa-{years}")
    keys = list(law(dict(ZERO), 2016)[0])
    sc = [dict(name=f"AA {y}", year=y, reform=None, outs=keys + ["income_tax", "personal_pension_contributions_tax"],
               homes=[dict(region=r.choice(NATIONS), bens=[dict(people=[rich(r, y)], inputs={})]) for _ in range(300)]) for y in years]
    a, b = run(main_root, sc, tmp_path, "main"), run(ROOT, sc, tmp_path, "branch")
    lines = [f"LAW {years}"]
    for s, m, n in zip(sc, a, b):
        ps = [h["bens"][0]["people"][0] for h in s["homes"]]
        wrong = {"main": Counter(), "here": Counter()}
        shown = []
        worse = 0
        for i, p in enumerate(ps):
            want, _ = law(p, s["year"])
            for k in keys:
                if abs(m[k][i] - want[k]) > 0.05:
                    wrong["main"][k[-22:]] += 1
                if abs(n[k][i] - want[k]) > 0.05:
                    wrong["here"][k[-22:]] += 1
                    worse += abs(n[k][i] - want[k]) > abs(m[k][i] - want[k]) + 0.05
                    if len(shown) < 2:
                        shown.append(f"   {k[-22:]} want {want[k]:.2f} here {n[k][i]:.2f} main {m[k][i]:.2f} {short(p)}")
        higher = sum(x - z > 0.05 for x, z in zip(m["personal_pension_contributions_tax"], n["personal_pension_contributions_tax"]))
        lower = sum(z - x > 0.05 for x, z in zip(m["personal_pension_contributions_tax"], n["personal_pension_contributions_tax"]))
        lines.append(f"{s['name']} people 300 taper {sum(x < AA[s['year']][2] for x in n['pension_annual_allowance'])} wrong main {dict(wrong['main'])} here {dict(wrong['here'])} "
                     f"further from law {worse}; charge falls {higher} rises {lower}")
        lines += shown
    pytest.fail(chop(lines))


SAME = ["adjusted_net_income", "personal_allowance", "income_tax_before_winter_fuel_payment_charge", "CB_HITC", "marriage_allowance",
        "pension_annual_allowance", "pension_annual_allowance_adjusted_income", "pension_annual_allowance_threshold_income", "child_benefit"]


def pair(r):
    """A home where one or both adults give shares out of pay, and the same home with that much less pay."""
    while True:
        h = home(r)
        if r.random() < 0.6:
            for ben in h["bens"]:
                if len(ben["people"]) > 1 and ben["people"][1]["age"] > 16:
                    ben["inputs"]["is_married"] = True
                    ben["people"][2:] = [child(4)]
        ps = [p for b in h["bens"] for p in b["people"]]
        for p in ps:
            for k in ("trading_loss", "self_employment_income"):
                p[k] = max(0.0, p[k]) if k != "trading_loss" else 0.0
            room = p["employment_income"] - p["employee_pension_contributions"] - 1.0 * p["personal_pension_contributions"]
            p["charitable_investment_gifts"] = float(min(p["charitable_investment_gifts"], max(0, room - 1))) if room > 1 else 0.0
        if any(p["charitable_investment_gifts"] > 0 for p in ps):
            break
    less = json.loads(json.dumps(h))
    for p in (p for b in less["bens"] for p in b["people"]):
        p["employment_income"] -= max(0, p["charitable_investment_gifts"])
        p["charitable_investment_gifts"] = 0.0
    return h, less


@pytest.mark.parametrize("part", [[(y, "none") for y in range(2015, 2023)], [(y, "none") for y in range(2023, 2031)],
                                  [(2017, "taper70k"), (2022, "taper70k"), (2025, "split"), (2026, "split"), (2027, "split")],
                                  [(2025, "expandedMA"), (2026, "expandedMA"), (2026, "both"), (2027, "both"), (2026, "hh")]])
def test_gift_equals_less_pay(part, main_root, tmp_path):
    r = random.Random(f"eq-{part}")
    sc = []
    REFORMS["both"] = lambda y: {**REFORMS["split"](y), **REFORMS["expandedMA"](y)}
    REFORMS["hh"] = lambda y: {"gov.contrib.conservatives.cb_hitc_household": {f"{y}-01-01.{y}-12-31": True}}
    for y, k in part:
        pairs = [pair(r) for _ in range(150)]
        for j in (0, 1):
            sc.append(dict(name=f"EQ {y} {k}", year=y, reform=REFORMS[k] and REFORMS[k](y), homes=[q[j] for q in pairs], outs=SAME))
    a, b = run(main_root, sc, tmp_path, "main"), run(ROOT, sc, tmp_path, "branch")
    lines = ["PAIRS"]
    for i in range(0, len(sc), 2):
        P, B = walk(sc[i])
        row = [sc[i]["name"]]
        shown = []
        for tag, o in (("main", a), ("here", b)):
            bad, dear, by = set(), set(), Counter()
            for v in SAME:
                for q, (x, z) in enumerate(zip(o[i][v], o[i + 1][v])):
                    if abs(x - z) > 0.05:
                        h = B[q] if v in BEN else P[q][0]
                        bad.add(h)
                        by[v[-14:]] += 1
                        if v.startswith("income_tax") and x > z + 0.05:
                            dear.add(h)
                        if tag == "here" and len(shown) < 3 and (not v.startswith("income_tax") or x > z + 0.05):
                            hm = sc[i]["homes"][h]
                            shown.append(f"   {v[-20:]} gift {x:.2f} lesspay {z:.2f} main {a[i][v][q]:.2f} {hm['region'][:5]} " + " | ".join(
                                " + ".join(str(short(p)) for p in ben["people"]) + str(ben["inputs"]) for ben in hm["bens"]))
            row.append(f"{tag}: homes 150 differ {len(bad)} pay more than with less pay {len(dear)} {dict(by)}")
        lines += [" ; ".join(row)] + shown
    pytest.fail(chop(lines))
