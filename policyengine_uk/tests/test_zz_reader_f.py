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



@pytest.mark.parametrize("years", [(2016, 2018, 2020), (2022, 2024, 2026, 2029)])
def test_supplied_income(years, main_root, tmp_path):
    """Entering the right adjusted (or net) income must give the results of the same home without it."""
    r = random.Random(f"sup-{years}")
    outs = PERSON + BEN + HH
    base = [dict(name=f"SUP {y}", year=y, reform=None, homes=[home(r) for _ in range(80)], outs=outs) for y in years]
    free = run(ROOT, base, tmp_path, "free")
    lines = ["SUPPLIED"]
    for key in ("adjusted_net_income", "net_income"):
        sc = json.loads(json.dumps(base))
        for s, o in zip(sc, free):
            for (h, b, p), v in zip(walk(s)[0], o[key]):
                p[key] = round(v, 2)
        a, b = run(main_root, sc, tmp_path, "main" + key), run(ROOT, sc, tmp_path, "branch" + key)
        for s, f, m, n in zip(sc, free, a, b):
            P, B = walk(s)
            gift = {h for h, _, p in P if p["charitable_investment_gifts"] != 0}
            row, shown = [f"{key} {s['name']}"], []
            for tag, o in (("main", m), ("here", n)):
                bad, by = set(), Counter()
                for v in outs:
                    for i, (x, z) in enumerate(zip(f[v], o[v])):
                        if abs(x - z) > 0.05 * max(1, abs(x) / 65536):
                            h = P[i][0] if v in PERSON else B[i] if v in BEN else i
                            if tag == "here" and h not in bad and len(shown) < 2:
                                shown.append(f"   {v} free {x:.2f} supplied {z:.2f} main {m[v][i]:.2f} " + " | ".join(
                                    " + ".join(str(short(p)) for p in ben["people"]) for ben in s["homes"][h]["bens"]))
                            bad.add(h)
                            by[v[:20]] += 1
                row.append(f"{tag} homes 80 differ {len(bad)} (with gift {len(bad & gift)}) {dict(by)}")
            lines += ["; ".join(row)] + shown
    pytest.fail(chop(lines))


def test_exact_limits_in_pence(main_root, tmp_path):
    """Pay in pence and a gift (or a relief-at-source pension payment) that leaves exactly the limit, or a penny over."""
    r = random.Random("pence")
    lines = ["PENCE"]
    sc = []
    for y in (2022, 2026):
        for kind in ("charitable_investment_gifts", "personal_pension_contributions"):
            for limit in (60000, 80000, 100000):
                for over in (0, 1):
                    homes = []
                    for _ in range(100):
                        x = r.randint(100, 9000000)
                        a = dict(ZERO, age=35, employment_income=(limit * 100 + x + over) / 100)
                        a[kind] = x / 100
                        homes.append(dict(region="LONDON", bens=[dict(people=[a, child(4)], inputs=dict(child_benefit_opts_out=False))]))
                    sc.append(dict(name=f"{y} {kind[:10]} {limit} over {over}p", year=y, reform=None, homes=homes,
                                   outs=["adjusted_net_income", "personal_allowance", "CB_HITC", "tax_free_childcare_meets_income_requirements"]))
    a, b = run(main_root, sc, tmp_path, "main"), run(ROOT, sc, tmp_path, "branch")
    for s, m, n in zip(sc, a, b):
        row = []
        for o in (m, n):
            adults = {v: o[v][::2] for v in s["outs"]}
            row.append(" ".join([f"ani {min(adults['adjusted_net_income']):.4f}..{max(adults['adjusted_net_income']):.4f}"] + [
                f"{v[:8]} {dict(Counter(round(x, 2) for x in adults[v]).most_common(3))}" for v in s["outs"][1:]]))
        lines.append(f"{s['name']} MAIN {row[0]} HERE {row[1]}")
    pytest.fail(chop(lines))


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



def test_law_taper_late_and_riser(main_root, tmp_path):
    keys = list(law(dict(ZERO), 2016)[0])
    outs = keys + ["income_tax", "personal_pension_contributions_tax", "employment_income", "net_income", "allowances", "personal_allowance",
                   "taxable_savings_interest_income", "taxable_dividend_income", "pension_contributions_for_annual_allowance"]
    r = random.Random(f"aa-{range(2016, 2024)}")
    sc = [dict(name="AA 2016", year=2016, reform=None, outs=outs,
               homes=[dict(region=r.choice(NATIONS), bens=[dict(people=[rich(r, 2016)], inputs={})]) for _ in range(300)])]
    r = random.Random("late")
    sc += [dict(name=f"AA {y}", year=y, reform=None, outs=outs,
                homes=[dict(region=r.choice(NATIONS), bens=[dict(people=[rich(r, y)], inputs={})]) for _ in range(300)]) for y in (2029, 2030)]
    a, b = run(main_root, sc, tmp_path, "main"), run(ROOT, sc, tmp_path, "branch")
    lines = ["LATE"]
    for s, m, n in zip(sc, a, b):
        ps = [h["bens"][0]["people"][0] for h in s["homes"]]
        wrong = {"main": Counter(), "here": Counter()}
        shown, cut = [], 0
        for i, p in enumerate(ps):
            q = dict(p, employment_income=n["employment_income"][i])
            cut = max(cut, p["employment_income"] - q["employment_income"])
            want, _ = law(q, s["year"])
            for k in keys:
                lim = 1.01 if k == "pension_annual_allowance" else 0.08
                wrong["main"][k[-22:]] += abs(m[k][i] - want[k]) > lim
                if abs(n[k][i] - want[k]) > lim:
                    wrong["here"][k[-22:]] += 1
                    if len(shown) < 2:
                        shown.append(f"   {k[-22:]} want {want[k]:.2f} here {n[k][i]:.2f} main {m[k][i]:.2f} pay {q['employment_income']:.2f} {short(p)}")
            t = "personal_pension_contributions_tax"
            if n[t][i] - m[t][i] > 0.05 and s["year"] == 2016:
                shown.append("   RISER " + str(short(p)) + s["homes"][i]["region"] + " " + "; ".join(f"{v[:26]} {m[v][i]:.2f}->{n[v][i]:.2f}" for v in outs))
        lines += [f"{s['name']} greatest pay cut {cut:.2f} wrong main {dict(wrong['main'])} here {dict(wrong['here'])}"] + shown
    pytest.fail(chop(lines))
