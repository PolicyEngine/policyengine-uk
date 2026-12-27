"""Throwaway: made-up families on main and here, against a sum worked from the Act."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

MAIN = "d4c6d17f2bced16d7a1ae27dbc343b4815ad0de9"

DRIVER = r'''
import json, sys
from fractions import Fraction as F
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation
where, out = sys.argv[1], sys.argv[2]
assert policyengine_uk.__file__.startswith(where), policyengine_uk.__file__
LAST = "tax_credits_previous_year_income"
KINDS = ["employment_income", "self_employment_income", "savings_interest_income",
  "other_investment_income", "dividend_income", "statutory_sick_pay", "payroll_giving",
  "gift_aid", "personal_pension_contributions", "employee_pension_contributions"]

def draw(rng, year):
    kind = rng.choice(["wtc", "both", "ctc"])
    couple = rng.random() < 0.4
    n = 0 if kind == "wtc" else int(rng.integers(1, 4))
    ages = []
    while len(ages) < n:
        a = int(rng.integers(2, 15)); born = year - a
        if born <= 2015 or (born >= 2019 and n < 3): ages.append(a)
    if kind == "wtc": hours = [30, 0]
    elif kind == "both": hours = [int(rng.choice([16, 30] if not couple else [24, 30])), 0]
    else: hours = [10, 0]
    top = {"wtc": 17000, "both": 30000, "ctc": 36000}[kind]
    adults = []
    for i in range(2 if couple else 1):
        p = {}
        if i == 0 or rng.random() < 0.4:
            p["employment_income"] = int(rng.integers(300000, top * 100 // (1 + i)))
        def some(name, chance, high):
            if rng.random() < chance: p[name] = int(rng.integers(100, high * 100))
        some("self_employment_income", 0.1, 6000); some("savings_interest_income", 0.2, 900)
        some("other_investment_income", 0.3, 3000); some("dividend_income", 0.1, 1500)
        if "employment_income" in p:
            some("statutory_sick_pay", 0.15, 3000); some("payroll_giving", 0.05, 300)
            some("employee_pension_contributions", 0.35, 2500)
        some("personal_pension_contributions", 0.2, 2500); some("gift_aid", 0.25, 800)
        p["hours"] = hours[i]; adults.append(p)
    return dict(year=year, kind=str(kind), couple=couple, ages=ages, adults=adults)

def income(f):
    """This year's income in exact pence: SI 2002/2006 regs 3, 4, 10."""
    s = lambda k: sum(a.get(k, 0) for a in f["adults"])
    one = max(s("savings_interest_income") + s("other_investment_income") + s("dividend_income") - 30000, 0)
    return max(F(one + s("employment_income") + s("statutory_sick_pay") - s("payroll_giving")
      + s("self_employment_income") - s("personal_pension_contributions")
      - s("employee_pension_contributions")) - F(s("gift_aid") * 5, 4), F(0))

Y = {2015: 0, 2016: 0, 2017: 0, 2018: 0, 2019: 0, 2020: 1, 2021: 2, 2022: 3, 2023: 4, 2024: 5}
R = dict(basic=[1960, 3040, 2005, 2070, 2280, 2435], second=[2010, 2045, 2060, 2125, 2340, 2500],
  thirty=[810, 825, 830, 860, 950, 1015], child=[2780, 2830, 2845, 2935, 3235, 3455],
  low=[6420, 6530, 6565, 6770, 7455, 7955], high=[16105, 16385, 16480, 17005, 18725, 19995])
def relevant(now, last, year):
    """TCA 2002 s. 7(3), SI 2002/2008 reg. 5."""
    if last is None: return now
    rise = 500000 if year == 2015 else 250000
    if now > last: return F(last) if now - last <= rise else now - rise
    return F(last) if last - now <= 250000 else now + 250000
def award(f, inc):
    """SI 2002/2008 regs 7 to 9 in pence, for a whole year."""
    y = f["year"]; k = Y[y]; days = 366 if y % 4 == 3 else 365
    day = lambda pounds: -(-pounds * 100 // days) * days
    w = c = 0
    kids = len(f["ages"])
    if f["kind"] != "ctc":
        w = day(R["basic"][k])
        if f["couple"] or kids: w += day(R["second"][k])
        if sum(a["hours"] for a in f["adults"]) >= 30: w += day(R["thirty"][k])
    if kids:
        c = kids * day(R["child"][k])
        if y < 2017 or any(y - a <= 2015 for a in f["ages"]): c += day(545)
    i = int(inc // 1); low, high = R["low"][k] * 100, R["high"][k] * 100
    left_w = max(w - max(i - low, 0) * 41 // 100, 0)
    if w: high = max(high, low + -(-100 * w // 41))
    left_c = max(c - max(i - high, 0) * 41 // 100, 0)
    t = left_w + left_c
    return t if t >= 2600 else 0

rng = np.random.default_rng(3728)
families = []
for year in range(2015, 2025):
    got = 0
    while got < 300:
        f = draw(rng, year); now = income(f)
        way = ["rise", "fall", "same"][got % 3]
        last = int(now // 1)
        step = int(np.exp(rng.uniform(np.log(10000), np.log(1200000))))
        if way == "rise": last -= step
        if way == "fall": last += step
        if last < 0: continue
        if award(f, relevant(now, last, year)) == 0 and award(f, now) == 0 and rng.random() < 0.8: continue
        f.update(way=way, last=last, law=award(f, relevant(now, last, year)), plain=award(f, now), now=float(now))
        families.append(f); got += 1

def simulate(chosen, year, entered):
    people, units, homes = {}, {}, {}
    for i, f in enumerate(chosen):
        m = []
        for j, a in enumerate(f["adults"]):
            n = f"a{i}_{j}"; m.append(n)
            people[n] = {"age": {year: 35 + j}, "hours_worked": {year: 52 * a["hours"]},
              **{k: {year: a[k] / 100} for k in KINDS if k in a}}
        if f["kind"] != "ctc": people[m[0]]["working_tax_credit_reported"] = {year: 1}
        if f["kind"] != "wtc": people[m[0]]["child_tax_credit_reported"] = {year: 1}
        for j, age in enumerate(f["ages"]):
            n = f"c{i}_{j}"; m.append(n); people[n] = {"age": {year: age}}
        units[f"u{i}"] = {"members": m, "is_married": {year: f["couple"]}, "would_claim_uc": {year: False},
          "would_claim_CTC": {year: True}, "would_claim_WTC": {year: True},
          **({LAST: {year: f["last"] / 100}} if entered else {})}
        homes[f"h{i}"] = {"members": m}
    return Simulation(situation={"people": people, "benunits": units, "households": homes})

result = {"families": families}
pair = LAST in policyengine_uk.CountryTaxBenefitSystem().variables
for name in ("without", "with") if pair else ("without",):
    awards, incomes = [], []
    for year in range(2015, 2025):
        sim = simulate([f for f in families if f["year"] == year], year, name == "with")
        awards += [float(x) for x in sim.calculate("tax_credits", year)]
        incomes += [float(x) for x in sim.calculate("tax_credits_current_year_income", year)]
    result[name] = awards; result["income_" + name] = incomes

# Single families of the descriptions.
def one(adult, unit=None, kids=(), year=2024, want=("working_tax_credit",)):
    adult = {"age": 35, **adult}; people = {"a": {k: {year: v} for k, v in adult.items()}}
    for j, x in enumerate(kids): people[f"c{j}"] = {"age": {year: x}}
    unit = {"would_claim_uc": False, "would_claim_CTC": True, "would_claim_WTC": True, **(unit or {})}
    unit = {k: v for k, v in unit.items() if pair or k != LAST}
    sim = Simulation(situation={"people": people, "benunits": {"u": {"members": list(people), **{k: {year: v} for k, v in unit.items()}}},
      "households": {"h": {"members": list(people)}}})
    return [round(float(sim.calculate(w, year)[0]), 4) for w in want]
old = {"age": 60, "weekly_hours": 16, "working_tax_credit_reported": 1}
INC = "tax_credits_current_year_income"
W = ("working_tax_credit", INC)
s = {}
for label, pay, more in [("other investment", 10000, {"other_investment_income": 1000}), ("pension", 10000, {"personal_pension_contributions": 1000}),
  ("gift 80", 13000, {"gift_aid": 80}), ("sick", 10000, {"statutory_sick_pay": 1000}),
  ("sick and pension", 10000, {"statutory_sick_pay": 1000, "personal_pension_contributions": 1000}), ("sick -500", 10000, {"statutory_sick_pay": -500})]:
    s[label] = one({**old, "employment_income": pay, **more}, want=W)
s["review P1 fall"] = one({**old, "employment_income": 11000, "personal_pension_contributions": 1000}, {LAST: 11000}, want=W)
s["review P1 rise"] = one({**old, "employment_income": 10000, "other_investment_income": 1000}, {LAST: 10000}, want=W)
CR = "meets_child_tax_credit_criteria_for_targeted_childcare_entitlement"
for pay in (16191, 16190.01, 16190, 16189.99):
    s[f"mother {pay}"] = one({"age": 30, "employment_income": pay, "statutory_maternity_pay": 1800, "statutory_maternity_pay_weeks": 10,
      "personal_pension_contributions": 800, "child_tax_credit_reported": 1}, kids=(2,), want=(INC, CR))
both = {"hours_worked": 1040, "working_tax_credit_reported": 1, "child_tax_credit_reported": 1}
for last in (None, 21000):
    s[f"18,000 less 1,200 after {last}"] = one({**both, "employment_income": 18000, "personal_pension_contributions": 1200}, {} if last is None else {LAST: last}, (8,), want=("tax_credits", INC))
work = {**both, "hours_worked": 1560}
for label, a, last, year in [("20-21", {"employment_income": 20000, "statutory_sick_pay": 1000, "child_tax_credit_reported": 1}, 20000, 2024),
  ("20-24", {**work, "employment_income": 24000}, 20000, 2024), ("24-20", {**work, "employment_income": 20000}, 24000, 2024),
  ("gift 13,750 after 17,500", {**both, "employment_income": 13750, "gift_aid": 160}, 17500, 2024),
  ("29,700 to 27,200", {"employment_income": 27200, "child_tax_credit_reported": 1}, 29700, 2024)]:
    want = ("tax_credits", "working_tax_credit")
    s[label] = [one(a, {}, (8,), year, want), one(a, {LAST: last}, (8,), year, want)]
result["single"] = s
json.dump(result, open(out, "w"))
'''


def test_pair(tmp_path):
    root = Path(__file__).resolve().parents[2]

    def git(*a):
        subprocess.run(["git", "-C", str(root), *a], check=True, capture_output=True)

    git("fetch", "-q", "--depth", "1", "origin", MAIN)
    main = tmp_path / "main"
    git("worktree", "add", "-q", "--detach", str(main), MAIN)
    (tmp_path / "driver.py").write_text(DRIVER)
    got = []
    jobs = []
    for where in (main, root):
        out = tmp_path / f"{where.name}.json"
        jobs.append(
            (
                out,
                subprocess.Popen(
                    [sys.executable, str(tmp_path / "driver.py"), str(where), str(out)],
                    env={**os.environ, "PYTHONPATH": str(where)},
                    cwd=tmp_path,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                ),
            )
        )
    for out, job in jobs:
        said, _ = job.communicate()
        if job.returncode:
            pytest.fail(said[-3000:], pytrace=False)
        got.append(json.loads(out.read_text()))
    old, new = got
    fams = new["families"]
    assert fams == old["families"]
    lines = []
    for name in ("with", "without") if "with" in new else ("without",):
        for way in ("all", "rise", "fall", "same"):
            chosen = [i for i, f in enumerate(fams) if way in ("all", f["way"])]
            near = far = same = right = wrong_before = 0
            best = worst = (0, 0)
            for i in chosen:
                law = fams[i]["law"] / 100
                a, b = abs(old["without"][i] - law), abs(new[name][i] - law)
                right += b < 0.006
                wrong_before += a >= 0.006
                if b < a - 0.006:
                    near += 1
                    best = max(best, (a - b, i))
                elif b > a + 0.006:
                    far += 1
                    worst = max(worst, (b - a, i))
                else:
                    same += 1
            lines.append(
                f"{name} {way}: n {len(chosen)} wrong on main {wrong_before} nearer {near} further {far} same {same} right {right} best {best[0]:.2f} worst {worst[0]:.2f}"
            )
            if way == "all" and far:
                i = worst[1]
                lines.append(
                    f"worst: {json.dumps(fams[i])} main {old['without'][i]:.2f} here {new[name][i]:.2f}"
                )
            if way == "all":
                i = best[1]
                lines.append(
                    f"best: {json.dumps(fams[i])} main {old['without'][i]:.2f} here {new[name][i]:.2f}"
                )
    # The model against the sum on this year's income alone, and the income itself.
    plain = [
        i for i, f in enumerate(fams) if abs(new["without"][i] - f["plain"] / 100) >= 0.006
    ]
    inc = [
        i
        for i, f in enumerate(fams)
        if abs(new["income_without"][i] - f["now"] / 100) >= 0.006
    ]
    lines.append(f"without: differ from my sum on this year's income {len(plain)}; income differs {len(inc)}")
    if "with" in new:
        off = [i for i, f in enumerate(fams) if abs(new["with"][i] - f["law"] / 100) >= 0.006]
        lines.append(f"with: differ from my sum {len(off)}")
        plain = off + plain
    for i in (plain + inc)[:6]:
        lines.append(f"off: {json.dumps(fams[i])} main {old['without'][i]:.2f} here {new['without'][i]:.2f} {new.get('with', new['without'])[i]:.2f} income {new['income_without'][i]:.2f}")
    kinds = {k: sum(f["kind"] == k for f in fams) for k in ("wtc", "both", "ctc")}
    lines.append(f"kinds {kinds}; law nil {sum(f['law'] == 0 for f in fams)}; couples {sum(f['couple'] for f in fams)}")
    for k in new["single"]:
        lines.append(f"{k}: main {old['single'][k]} here {new['single'][k]}")
    pytest.fail("\n".join(y for x in lines for y in [x[j : j + 380] for j in range(0, len(x), 380)]), pytrace=False)
