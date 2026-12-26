"""Maintenance loans of made-up homes in England, 2024-25, beside the law.

Law: SI 2011/1986 regs 80A, 90(1)(a) and Schedule 4 paras 2 to 5.
"""

import json
import random
import sys
from collections import Counter

YEAR = 2024


def P(age, pay=0, **k):
    d = dict(age=age, employment_income=pay)
    d.update(k)
    return d


def law_loan(income, home):
    top, step, low = (8610, 6.91, 3790) if home else (10227, 6.84, 4767)
    steps = int(max(0, round(income - 25000, 2)) / step + 1e-9)
    return max(low, top - steps)


def simulate(homes, fields=()):
    """homes: list of (units, tenure). Returns loan, income and rate of S."""
    from policyengine_uk import Simulation

    people, benunits, households = {}, {}, {}
    names = []
    keys = {k for units, _ in homes for u in units for p in u.values() for k in p}
    keys |= {"in_HE"}
    default = dict(
        in_HE=False,
        is_parent=False,
        employment_income=0,
        personal_pension_contributions=0,
        savings_interest_income=0,
        trading_loss=0,
        current_education="NOT_IN_EDUCATION",
        maintenance_loan_living_arrangement="AWAY_OUTSIDE_LONDON",
    )
    for h, (units, tenure) in enumerate(homes):
        members = []
        for u, unit in enumerate(units):
            ids = []
            for name, data in unit.items():
                pid = f"h{h}_{name}"
                d = {k: data.get(k, default.get(k)) for k in keys}
                d["maintenance_loan_entitled_to_benefits"] = False
                people[pid] = {k: {YEAR: v} for k, v in d.items() if v is not None}
                ids.append(pid)
                names.append(pid)
            benunits[f"h{h}_u{u}"] = {"members": ids}
            members += ids
        households[f"h{h}"] = {
            "members": members,
            "region": {YEAR: "NORTH_WEST"},
        }
        if tenure:
            households[f"h{h}"]["tenure_type"] = {YEAR: tenure}
    sim = Simulation(
        situation=dict(people=people, benunits=benunits, households=households)
    )
    loan = sim.calculate("maintenance_loan", YEAR)
    income = sim.calculate("maintenance_loan_household_income", YEAR)
    where = names.index
    return [
        (round(float(loan[i]), 2), round(float(income[i]), 2))
        for i in (where(f"h{h}_S") for h in range(len(homes)))
    ]


H = dict(maintenance_loan_living_arrangement="LIVING_WITH_PARENTS")


def S(age=20, pay=0, **k):
    return P(age, pay, in_HE=True, **k)


RENT, OWN = "RENT_PRIVATELY", "OWNED_OUTRIGHT"
UP = dict(current_education="UPPER_SECONDARY")
NAMED = []
for t in (RENT, OWN, None):
    n = t or "no tenure"
    NAMED += [
        (f"sep entered, parent 48 28k pension 2500, {n}",
         [dict(p=P(48, 28000, personal_pension_contributions=2500)), dict(S=S(**H))], t, 25500),
        (f"sep entered, parent 48 26k, child 10, {n}",
         [dict(p=P(48, 26000), c=P(10)), dict(S=S(**H))], t, 24870),
        (f"sep entered, parents 50k, sister 17 on 3k, {n}",
         [dict(p=P(48, 50000), c=P(17, 3000)), dict(S=S(**H))], t, 48870),
        (f"sep entered, parent 60 28k pension 2500, {n}",
         [dict(p=P(60, 28000, personal_pension_contributions=2500)), dict(S=S(**H))], t, 25500),
        (f"one family, lone mother 48 50k, student 19, {n}",
         [dict(p=P(48, 50000), S=S(19))], t, 50000),
        (f"one family, lone mother 48 50k, student 19, baby brother 3, {n}",
         [dict(p=P(48, 50000), S=S(19), c=P(3))], t, 48870),
        (f"one family, lone mother 48 50k, student 19, brother 10, {n}",
         [dict(p=P(48, 50000), S=S(19), c=P(10))], t, 48870),
        (f"one family, parents 50k, {n}",
         [dict(p=P(48, 30000), q=P(46, 20000), S=S(19))], t, 50000),
        (f"one family, parents 50k, student with savings 1k, {n}",
         [dict(p=P(48, 30000), q=P(46, 20000), S=S(19, savings_interest_income=1000))], t, 51000),
        (f"one family, parents 26k, brother 18 no education entry, {n}",
         [dict(p=P(48, 26000), q=P(46), b=P(18), S=S(20))], t, 26000),
        (f"one family, parents 50k, brother 19 also student, {n}",
         [dict(p=P(48, 30000), q=P(46, 20000), b=P(19, in_HE=True), S=S(20))], t, 48870),
        (f"one family, father trading loss 8k, {n}",
         [dict(p=P(48, 30000, trading_loss=8000), q=P(46, 20000), S=S(19))], t, 50000),
        (f"lone mother student 20, own baby, grandmother 48 45k, {n}",
         [dict(p=P(48, 45000)), dict(S=S(20, is_parent=True), c=P(1))], t, 0),
        (f"student 26 with parents, one family, {n}",
         [dict(p=P(58, 30000), q=P(56, 20000), S=S(26))], t, 0),
    ]


def draw(rng, entered, roles):
    age = rng.randint(18, 24)
    mother = age + rng.randint(18, 42)
    couple = rng.random() < 0.65
    layout = rng.choice(["one", "sep"])
    parents = {"m": P(mother, rng.choice([0, 12000, 20000, 26000, 32000, 45000]))}
    if couple:
        parents["f"] = P(
            max(age + 18, mother + rng.randint(-8, 14)),
            rng.choice([0, 15000, 24000, 30000, 40000]),
        )
    law = 0
    for q in parents.values():
        if rng.random() < 0.25:
            q["personal_pension_contributions"] = rng.choice([1500, 3000, 6000])
            relief = min(
                q["personal_pension_contributions"], max(3600, q["employment_income"])
            )
        else:
            relief = 0
        if rng.random() < 0.08 and q["employment_income"] > 10000:
            q["trading_loss"] = 3000
        law += max(0, q["employment_income"] - relief)
    main_unit, others = dict(parents), []
    for i in range(rng.choice([0, 0, 1, 1, 2, 3])):
        a = rng.randint(1, 27)
        if a >= mother - 17:
            continue
        kid = P(a)
        if a < 16 or (a < 20 and rng.random() < 0.6):
            if a >= 16:
                kid.update(UP)
            law -= 1130
            if a >= 16 and rng.random() < 0.3:
                kid["employment_income"] = 3000
            main_unit[f"c{i}"] = kid
        else:
            kid["employment_income"] = rng.choice([0, 8000, 20000])
            if a < 18:
                continue
            if layout == "one" and rng.random() < 0.5:
                main_unit[f"c{i}"] = kid
            else:
                others.append({f"c{i}": kid})
    student = S(age)
    if rng.random() < 0.1:
        student["savings_interest_income"] = 1500
        law += 1500
    if entered:
        student.update(H)
    units = [main_unit] + others
    if layout == "one":
        main_unit["S"] = student
    else:
        units.append({"S": student})
    if rng.random() < 0.12:
        units.append({"g": P(mother + rng.randint(20, 32), 11000)})
    if roles:
        for u in units:
            first = [k for k in u if k in ("m", "f")] or list(u)[:1]
            for k, q in u.items():
                q["is_claimant_or_partner"] = k in first
    tenure = rng.choice([RENT, OWN])
    label = f"{layout} {'couple' if couple else 'lone'} {tenure[:4]}"
    return units, tenure, label, max(0, law)


def build():
    out = {}
    rng = random.Random(37430)
    for entered in (False, True):
        for roles in (False, True):
            out[f"entered={entered} roles={roles}"] = [
                draw(rng, entered, roles) for _ in range(900)
            ]
    return out


if sys.argv[1] == "run":
    result = {"named": [simulate([(u, t)])[0] for _, u, t, _ in NAMED]}
    for key, homes in build().items():
        # One simulation per group: every home in it has the same kinds of entry.
        result[key] = simulate([(u, t) for u, t, _, _ in homes])
    json.dump(result, open(sys.argv[2], "w"))
else:
    main, branch = (json.load(open(f)) for f in sys.argv[2:4])
    print("NAMED: main / branch / law  (loan, income)")
    for (label, u, t, inc), m, b in zip(NAMED, main["named"], branch["named"]):
        print(f"{label}: {m} / {b} / ({law_loan(inc, True)}, {inc})")
    for key, homes in build().items():
        n, better, worse = Counter(), Counter(), Counter()
        shown = Counter()
        lines = []
        right_m, right_b = Counter(), Counter()
        for (u, t, label, inc), m, b in zip(homes, main[key], branch[key]):
            law = law_loan(inc, True)
            n[label] += 1
            dm, db = abs(m[0] - law), abs(b[0] - law)
            right_m[label] += dm < 1.01
            right_b[label] += db < 1.01
            if db < dm - 0.5:
                better[label] += 1
            if db > dm + 0.5:
                worse[label] += 1
                shown[label] += 1
                if shown[label] <= 6:
                    lines.append(f"  WORSE {label} main {m} branch {b} law {law, inc} {u}")
        print(f"\n== {key}")
        for label in sorted(n):
            print(
                f"{label}: n {n[label]}, right on main {right_m[label]}, right here "
                f"{right_b[label]}, nearer {better[label]}, further {worse[label]}"
            )
        print("\n".join(lines))
