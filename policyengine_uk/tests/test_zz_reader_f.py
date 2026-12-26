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


PARTS = {"early": [(y, "none") for y in range(2015, 2021)], "mid": [(y, "none") for y in range(2021, 2026)],
         "late": [(y, "none") for y in range(2026, 2031)],
         "reform": [(2016, "taper70k"), (2021, "taper70k"), (2026, "taper70k"), (2026, "expandedMA"), (2026, "split")]}


@pytest.mark.parametrize("part", list(PARTS))
def test_main_against_branch(part, main_root, tmp_path):
    r = random.Random("f-3615-" + part)
    sc = [dict(name=f"{y} {k}", year=y, reform=REFORMS[k] and REFORMS[k](y), homes=[home(r) for _ in range(90)], outs=PERSON + BEN + HH)
          for y, k in PARTS[part]]
    a, b = run(main_root, sc, tmp_path, "main"), run(ROOT, sc, tmp_path, "branch")
    pytest.fail(chop([part] + compare(sc, a, b)))
