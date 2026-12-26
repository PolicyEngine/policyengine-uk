"""Throwaway: 2,000 drawn borrowers a year, the same file on main and on the branch."""
import hashlib
import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.system import system

Q = "is_in_plan_2_course_period"
HAS = Q in system.variables
PLANS = ["PLAN_2", "PLAN_2", "PLAN_2", "PLAN_2", "PLAN_1", "PLAN_4", "PLAN_5", "POSTGRADUATE", "NONE"]
NATIONS = {"ENGLAND": ["LONDON", "NORTH_WEST", "SOUTH_EAST"], "WALES": ["WALES"], "SCOTLAND": ["SCOTLAND"], "NI": ["NORTHERN_IRELAND"]}
EDGES = [0, 21000, 25000, 25725, 26575, 27295, 28470, 29385, 41000, 45000, 46305, 47835, 49130, 51245, 52885, 54465, 44268, 44269]
OTHER = ["student_loan_repayment", "student_loan_balance", "income_tax", "household_net_income", "household_benefits", "household_tax"]


def draw(year):
    rng = np.random.default_rng(990000 + year)
    people, benunits, homes, info, answers = {}, {}, {}, [], {}
    n = 0

    def person(kind, nation, borrower=True, answered=False):
        nonlocal n
        name = f"p{n}"
        n += 1
        r = rng.random()
        if r < 0.3:
            pay = float(rng.choice(EDGES)) + float(rng.choice([0, 0, 1, -1, 0.01, -0.01]))
            pay = max(pay, 0)
        elif r < 0.9:
            pay = round(float(rng.uniform(0, 80000)), 2)
        else:
            pay = round(float(rng.uniform(80000, 160000)), 2)
        d = {"age": int(rng.integers(18, 72)), "employment_income": pay}
        if borrower:
            d["student_loan_plan"] = str(rng.choice(PLANS))
            if rng.random() < 0.4:
                d["student_loan_balance"] = float(rng.integers(0, 90000))
        if rng.random() < 0.2:
            d["self_employment_income"] = float(rng.integers(-15000, 40000))
        if rng.random() < 0.2:
            d["savings_interest_income"] = float(rng.choice([0, 500, 1999, 2000, 2001, 6000]))
        if rng.random() < 0.1:
            d["dividend_income"] = float(rng.integers(0, 9000))
        if rng.random() < 0.1:
            d["private_pension_income"] = float(rng.integers(0, 30000))
        if rng.random() < 0.1:
            d["employee_pension_contributions"] = float(rng.integers(0, 6000))
        a = int(rng.integers(0, 2))
        people[name] = {k: {year: v} for k, v in d.items()}
        if answered:
            answers[name] = bool(a)
        info.append((name, kind, nation, d.get("student_loan_plan", "NONE"), answered))
        return name

    h = 0
    borrowers = 0
    while borrowers < 2000:
        nation = list(NATIONS)[h % 4]
        kind = ["single", "couple", "two families", "couple, nobody", "single answered", "borrower+other+child"][(h // 4) % 6]
        first = person(kind, nation, answered=kind in ("couple", "two families", "single answered"))
        members = [first]
        borrowers += 1
        if kind in ("couple", "couple, nobody"):
            members.append(person(kind, nation)); borrowers += 1
            benunits[f"b{h}"] = {"members": list(members)}
        elif kind == "two families":
            members.append(person(kind, nation)); borrowers += 1
            benunits[f"b{h}"] = {"members": [members[0]]}
            benunits[f"b{h}x"] = {"members": [members[1]]}
        elif kind == "borrower+other+child":
            members.append(person(kind, nation, borrower=False))
            c = f"p{n}"; n += 1
            people[c] = {"age": {year: int(rng.integers(0, 16))}}
            info.append((c, kind, nation, "NONE", False))
            members.append(c)
            benunits[f"b{h}"] = {"members": list(members)}
        else:
            benunits[f"b{h}"] = {"members": list(members)}
        homes[f"h{h}"] = {"members": members, "region": {year: str(rng.choice(NATIONS[nation]))},
                          "rent": {year: float(rng.integers(0, 15000))}, "council_tax": {year: 1500.0}}
        h += 1
    return dict(people=people, benunits=benunits, households=homes), info, answers


def dig(a):
    return hashlib.sha256(np.asarray(a, dtype="<f4").tobytes()).hexdigest()[:6]


@pytest.mark.parametrize("year", range(2015, 2031))
def test_draw(year):
    import copy
    situation, info, answers = draw(year)
    keys = list(situation["people"])
    kinds = np.array([i[1] for i in info]); nations = np.array([i[2] for i in info])
    plans = np.array([i[3] for i in info]); answered = np.array([i[4] for i in info])
    assert keys == [i[0] for i in info]
    s0 = Simulation(situation=copy.deepcopy(situation))
    mixed = copy.deepcopy(situation)
    if HAS:
        for k, v in answers.items():
            mixed["people"][k][Q] = {year: v}
    s1 = Simulation(situation=mixed)
    out = [f"T{year} n{len(info)} a{answered.sum()}"]
    rs = {}
    for v in ("student_loan_interest_rate", "plan_2_interest_rate"):
        r0, r1 = (np.array(s.calculate(v, year)) for s in (s0, s1))
        rs[v] = (r0, r1)
        out.append(v[0] + ":" + "/".join(dig(r0[nations == x]) for x in NATIONS)
                   + "|" + "/".join(dig(r1[(nations == x) & ~answered]) for x in NATIONS)
                   + "|" + "/".join(dig(r1[(kinds == x) & ~answered]) for x in ("couple", "two families", "couple, nobody", "borrower+other+child")))
        out.append("P" + "/".join(dig(r0[plans == p]) for p in sorted(set(PLANS))))
    o = [dig(s0.calculate(v, year)) + "=" + dig(s1.calculate(v, year)) for v in OTHER]
    out.append("O" + " ".join(o))
    r0, r1 = rs["student_loan_interest_rate"]
    d = (r1 - r0) * 100
    yes = np.array([answers.get(k) is True for k in keys]); no = np.array([answers.get(k) is False for k in keys])
    for nm, m in (("yes", yes), ("no", no), ("none", ~answered)):
        out.append(f"{nm}:{(d[m] != 0).sum()}/{(m & (plans == 'PLAN_2')).sum()} {d[m].min():+.4f}..{d[m].max():+.4f} nonP2 {(d[m & (plans != 'PLAN_2')] != 0).sum()}")
    pytest.fail("\n".join(["Z " + x for x in out]))
