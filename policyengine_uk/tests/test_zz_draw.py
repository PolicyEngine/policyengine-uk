"""Throwaway comparison of main with a change. Not for merging. Made-up homes."""

import json
import math
import os
import pathlib
import random
import subprocess
import sys
import time
from collections import Counter

BASE = "9e94c2bda1b2dcdc66d89007a79bdd4ea5d82762"
SEED = 40418
INC, ARR = "maintenance_loan_household_income", "maintenance_loan_living_arrangement"
OUT = ["maintenance_loan", INC, ARR, "travel_grant", "parents_learning_allowance",
       "childcare_grant", "maintenance_loan_entitled_to_benefits"]
HOME, LONDON, AWAY = "LIVING_WITH_PARENTS", "AWAY_IN_LONDON", "AWAY_OUTSIDE_LONDON"
KEYS = {HOME: "living_with_parents", LONDON: "away_in_london", AWAY: "away_outside_london"}
# How the students of a group are entered, and which awards that entry reaches.
ENTRY = {
    "in_HE": dict(in_HE=True),
    "education": dict(current_education="TERTIARY"),
    "eligible": dict(maintenance_loan_eligible=True),
    "eligible+home": dict(maintenance_loan_eligible=True),
    "higher": dict(maintenance_loan_in_higher_education=True),
    "abroad": dict(travel_grant_abroad_placement=True),
    "clinical": dict(travel_grant_clinical_placement=True),
    "PLA course": dict(parents_learning_allowance_course_eligible=True),
    "CCG full-time": dict(childcare_grant_full_time_student=True),
    "ADG course": dict(adult_dependants_grant_course_eligible=True),
}
LOAN = {"in_HE", "education", "eligible", "eligible+home", "higher"}


class Home:
    def __init__(self, kind, r, year, region, entry, roles, tenure):
        self.kind, self.r, self.year, self.region = kind, r, year, region
        self.entry, self.roles = entry, roles
        self.units, self.truth, self.tags, self.adults = [], {}, set(), set()
        self.away = LONDON if region == "LONDON" else AWAY
        self.tenure = r.choices(
            ["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE", "RENT_PRIVATELY", "RENT_FROM_COUNCIL", "RENT_FROM_HA"],
            [25, 30, 20, 15, 10])[0] if tenure else None

    def add(self, unit, name, age, adult=False, **x):
        while len(self.units) <= unit:
            self.units.append({})
        self.units[unit][name] = dict(age=int(age), **x)
        if adult:
            self.adults.add(name)


def norm(r, mu, sd, lo, hi):
    return int(min(hi, max(lo, round(r.gauss(mu, sd)))))


def earner(r, age):
    """Inputs of a grown-up and, by hand, the residual income before 1,130."""
    x, k = {}, r.random()
    if age >= 66:
        amount = r.randrange(3000, 30000)
        return dict(private_pension_income=amount), amount
    if k < 0.12:
        return x, 0
    pay = r.choice([r.randrange(6000, 25000), r.randrange(18000, 45000), r.randrange(25000, 85000)])
    x["self_employment_income" if k < 0.22 else "employment_income"] = pay
    total = pay
    if r.random() < 0.12:
        x["savings_interest_income"] = i = r.randrange(50, 4000)
        total += i
    if r.random() < 0.08:
        x["dividend_income"] = i = r.randrange(100, 9000)
        total += i
    if r.random() < 0.2:
        x["personal_pension_contributions"] = i = int(pay * r.uniform(0.02, 0.1))
        total -= i
    elif "employment_income" in x and r.random() < 0.3:
        x["employee_pension_contributions"] = i = int(pay * r.uniform(0.02, 0.09))
        total -= i
    return x, total


def studying(h, age, main=True):
    r, x, other = h.r, dict(ENTRY[h.entry]), 0
    if r.random() < 0.55:
        x["employment_income"] = r.randrange(500, 15000) if age < 25 else r.randrange(1000, 32000)
    if r.random() < 0.1:
        x["savings_interest_income"] = other = r.randrange(20, 3000)
    if main and (h.entry in ("abroad", "clinical") or (h.entry in LOAN and r.random() < 0.25)):
        if h.entry in LOAN:
            x["travel_grant_abroad_placement"] = True
        if h.entry == "clinical":
            x["travel_grant_income_assessed_support"] = True
        x["travel_grant_eligible_expenses"] = 3000
    return x, other


def brothers_and_sisters(h, unit, age, youngest_parent, spread):
    """Returns how many depend on the parents."""
    r, n = h.r, 0
    for i in range(r.choices([0, 1, 2, 3], [40, 36, 18, 6])[0]):
        a = age + r.choice([-13, -10, -7, -5, -4, -3, -2, -1, 1, 2, 3, 4, 6])
        if a < 0 or youngest_parent - a < 17:
            continue
        if a < 18:
            h.add(unit, f"k{i}", a)
            n += 1
            continue
        where = len(h.units) if spread and r.random() < 0.6 else unit
        k = r.random()
        if where != unit:
            h.adults.add(f"k{i}")
        if youngest_parent - a < 20 and a >= 20 and where == unit:
            h.tags.add("lone parent under 20 y older than a grown child")
        if k < 0.45:
            h.add(where, f"k{i}", a, employment_income=r.randrange(9000, 32000))
        elif k < 0.8:
            y, _ = studying(h, a, main=False)
            h.add(where, f"k{i}", a, **y)
            n += 1
            if h.entry not in ("in_HE", "education", "higher"):
                h.tags.add("studying sibling not entered by in_HE")
        else:
            h.add(where, f"k{i}", a)
            n += 1
    return n


def parents(h, unit, age, lone, step=False, oldest=48):
    """Adds the parents, and returns the residual income of both."""
    r = h.r
    mum = age + norm(r, 29, 6, 16, oldest)
    x, total = earner(r, mum)
    h.add(unit, "p1", mum, adult=True, **x)
    if lone:
        if h.tenure == "RENT_PRIVATELY":
            h.tags.add("lone parent rents privately")
        if mum - age < 20 and age >= 20:
            h.tags.add("lone parent under 20 y older than a grown child")
        return total, mum
    dad = (age + r.randrange(11, 45) if r.random() < 0.15 else max(age + 11, mum + norm(r, 0, 7, -20, 20))) if step else max(age + 17, mum + norm(r, 2, 4, -8, 14))
    if dad < 19:
        dad = 19
    if step and dad < age + 15:
        h.tags.add("step-parent under 15 y older")
    if abs(mum - dad) >= 20:
        h.tags.add("parents 20 y or more apart")
    x, more = earner(r, dad)
    h.add(unit, "p2", dad, adult=True, **x)
    return total + more, min(mum, dad)


def flag(h, *names):
    for u in h.units:
        for n in names:
            if n in u:
                u[n]["is_parent"] = True


def own_children(h, unit, age, n, childcare=True):
    for i in range(n):
        x = dict(childcare_expenses=4000) if childcare and i == 0 else {}
        h.add(unit, f"c{i}", h.r.randrange(0, max(1, min(14, age - 17))), **x)


def draw(kind, r, year, region, entry, roles, tenure):
    h = Home(kind, r, year, region, entry, roles, tenure)
    young = r.choices(range(18, 25), [14, 22, 22, 16, 11, 8, 7])[0]
    one = kind.endswith("one family")
    student = lambda unit, name, age, **y: (h.add(unit, name, age, **y))
    if kind.startswith(("both parents", "lone parent,", "step-parent")):
        lone = kind.startswith("lone")
        total, low = parents(h, 0, young, lone, kind.startswith("step"))
        x, other = studying(h, young)
        student(0 if one else 1, "s", young, **x)
        if not one:
            h.adults.add("s")
        n = brothers_and_sisters(h, 0, young, low, not one)
        if n and r.random() < 0.5:
            flag(h, "p1", "p2")
        h.truth["s"] = dict(cat=HOME, inc=total + other - 1130 * n)
    elif kind.startswith("parents and a grandparent"):
        total, low = parents(h, 0, young, r.random() < 0.3)
        x, other = studying(h, young)
        student(0 if one else 1, "s", young, **x)
        if not one:
            h.adults.add("s")
        n = brothers_and_sisters(h, 0, young, low, False)
        g = h.units[0]["p1"]["age"] + r.randrange(19, 33)
        x, _ = earner(r, g)
        h.add(len(h.units), "g", g, adult=True, **x)
        if g - young <= 50:
            h.tags.add("grandparent at most 50 y older")
        h.truth["s"] = dict(cat=HOME, inc=total + other - 1130 * n)
    elif kind.startswith("two students"):
        total, low = parents(h, 0, young, r.random() < 0.3, r.random() < 0.2)
        for name, a in (("s", young), ("s2", max(18, young - r.choice([0, 1, 2, 3])))):
            x, other = studying(h, a)
            student(0 if one else len(h.units), name, a, **x)
            if not one:
                h.adults.add(name)
            if low - a < 20 and a >= 20 and "p2" not in h.units[0]:
                h.tags.add("lone parent under 20 y older than a grown child")
            h.truth[name] = dict(cat=HOME, inc=total + other - 1130)
        if entry not in ("in_HE", "education", "higher"):
            h.tags.add("studying sibling not entered by in_HE")
    elif kind.startswith("mother studies"):
        mum = young + norm(r, 27, 5, 17, 42)
        x, total = earner(r, min(mum, 65))
        h.add(0, "p1", mum, adult=True, **x, **ENTRY[entry])
        if mum - young < 20 and young >= 20:
            h.tags.add("lone parent under 20 y older than a grown child")
        if tenure and h.tenure == "RENT_PRIVATELY":
            h.tags.add("lone parent rents privately")
        x, other = studying(h, young)
        student(0 if one else 1, "s", young, **x)
        if not one:
            h.adults.add("s")
        h.truth["s"] = dict(cat=HOME, inc=max(0, total - 1130) + other)
        if entry not in ("in_HE", "education", "higher"):
            h.tags.add("mother entered without in_HE")
    elif kind.startswith("25 or over with parents"):
        age = r.randrange(25, 40)
        _, low = parents(h, 0, age, r.random() < 0.35, r.random() < 0.15)
        x, other = studying(h, age)
        student(0 if one else 1, "s", age, **x)
        if not one:
            h.adults.add("s")
        h.truth["s"] = dict(cat=HOME, inc=other)
    elif kind == "alone or sharing":
        age = r.choice([young, young, r.randrange(25, 58)])
        x, other = studying(h, age)
        student(0, "s", age, **x)
        h.adults.add("s")
        if tenure:
            h.tenure = "RENT_PRIVATELY"
        for i in range(r.choice([0, 0, 1, 2, 3])):
            y = dict(ENTRY[entry]) if r.random() < 0.5 else dict(employment_income=r.randrange(12000, 38000))
            h.add(i + 1, f"m{i}", max(18, age + norm(r, 0, 4, -8, 12)), adult=True, **y)
        h.truth["s"] = dict(cat=h.away, inc=other)
    elif kind.startswith("partner"):
        age = r.randrange(19, 46) if "children" not in kind else r.randrange(23, 46)
        x, other = studying(h, age)
        student(0, "s", age, **x)
        mate = max(19, age + norm(r, 1, 4, -9, 12))
        x, total = earner(r, mate)
        if r.random() < 0.15:
            x |= ENTRY[entry]
            total = max(0, total - 1130)
        h.add(0, "partner", mate, adult=True, **x)
        h.adults.add("s")
        n = r.choice([1, 1, 2, 3]) if "children" in kind else 0
        own_children(h, 0, min(age, mate), n)
        if n:
            flag(h, "s", "partner")
        h.truth["s"] = dict(cat=h.away, inc=total + other - 1130 * n, mate=total, kids=n)
    elif kind == "lone parent at home":
        age = r.randrange(20, 46)
        x, other = studying(h, age)
        student(0, "s", age, is_parent=True, **x)
        h.adults.add("s")
        n = r.choice([1, 1, 2, 3])
        own_children(h, 0, age, n)
        h.truth["s"] = dict(cat=h.away, inc=other - 1130 * n, mate=0, kids=n)
    elif kind.startswith("three generations"):
        # A student with a child, and maybe a partner, at the student's own or the partner's parents'.
        couple, theirs = "couple" in kind, "partner's parents" in kind
        age = r.randrange(20, 38)
        mate = max(20, age + norm(r, 1, 3, -6, 8))
        _, low = parents(h, 0, mate if theirs else age, r.random() < 0.35, oldest=44)
        unit = 0 if one else 1
        x, other = studying(h, age)
        student(unit, "s", age, is_parent=True, **x)
        total = 0
        if couple:
            x, total = earner(r, mate)
            if r.random() < 0.15:
                x |= ENTRY[entry]
                total = max(0, total - 1130)
            h.add(unit, "partner", mate, is_parent=True, **x)
        if not one:
            h.adults |= {"s", "partner"}
            if age >= 25 and not theirs:
                h.tags.add("25 or over with a child, own family")
        n = r.choice([1, 1, 1, 2, 3])
        own_children(h, unit, min(age, mate) if couple else age, n)
        if one and n > 1:
            h.tags.add("two or more children of the student in the grandparents' family")
        gp = sorted((p["age"] for m, p in h.units[0].items() if m in ("p1", "p2")), reverse=True)
        near = gp[-1] if len(gp) > 1 else gp[0]
        if one and couple and near < max(age, mate) + 15:
            h.tags.add("partner under 15 y younger than the grandparent")
        if one and near < age + 15:
            h.tags.add("student under 15 y younger than the grandparent")
        if theirs:
            h.tags.add("partner's parents")
        if h.tenure == "RENT_PRIVATELY" and len(gp) == 1 and not one:
            h.tags.add("lone parent rents privately")
        h.truth["s"] = dict(cat=h.away if theirs else HOME, inc=total + other - 1130 * n, mate=total, kids=n)
    elif kind.startswith("sister with a child"):
        age = r.randrange(18, 34)
        total, low = parents(h, 0, age, r.random() < 0.3)
        sis = min(low - 17, max(19, age + r.randrange(-3, 9)))
        if sis < 18:
            sis = 18
        x, _ = earner(r, sis)
        h.add(0, "sis", sis, is_parent=True, **x)
        h.add(0, "nephew", r.randrange(0, max(1, min(12, sis - 17))))
        x, other = studying(h, age)
        student(0, "s", age, **x)
        # The nephew depends on the sister.
        h.truth["s"] = dict(cat=HOME, inc=(total if age < 25 else 0) + other)
        h.tags.add("sister with a child in the parents' family" + (", student under 25" if age < 25 else ", student 25 or over"))
    elif kind.startswith("care leaver"):
        age = r.randrange(18, 25)
        x, other = studying(h, age)
        x["maintenance_loan_care_leaver"] = True
        t = dict(cat=h.away, inc=other, care=True)
        if "with parents" in kind:
            parents(h, 0, age, r.random() < 0.4)
            student(0, "s", age, **x)
            t["cat"] = HOME
        elif r.random() < 0.4:
            student(0, "s", age, **x)
            h.adults.add("s")
            y, total = earner(r, age + 1)
            h.add(0, "partner", age + 1, adult=True, **y)
            t["inc"] = other + total
        else:
            student(0, "s", age, **x)
            h.adults.add("s")
            if r.random() < 0.5:
                h.add(1, "m0", age + 1, adult=True, employment_income=20000)
        h.truth["s"] = t
    elif kind.startswith("self-supported"):
        age = r.randrange(21, 25)
        parents(h, 0, age, r.random() < 0.3)
        x, other = studying(h, age)
        student(0 if one else 1, "s", age, maintenance_loan_self_supported=True, **x)
        if not one:
            h.adults.add("s")
        h.truth["s"] = dict(cat=HOME, inc=other)
    else:
        raise ValueError(kind)
    if entry in ("in_HE", "education", "higher", "CCG full-time"):
        for u in h.units:
            if "s" in u and u["s"].get("is_parent"):
                u["s"]["childcare_grant_full_time_student"] = True
                if entry == "CCG full-time":
                    u["s"]["childcare_grant_student_finance_eligible"] = True
    if entry == "eligible+home":
        for u in h.units:
            for n, p in u.items():
                p[ARR] = h.truth[n]["cat"] if n in h.truth else HOME if n.startswith("k") else h.away
    if entry == "eligible" and any(t["cat"] == HOME for t in h.truth.values()):
        h.tags.add("rate for living away: entered by maintenance_loan_eligible only")
    if roles:
        for u in h.units:
            for n, p in u.items():
                p["is_claimant_or_partner"] = n in h.adults
    return h


KINDS = {
    "both parents, one family": 13, "both parents, two families": 11,
    "lone parent, one family": 7, "lone parent, two families": 6,
    "step-parent, one family": 6, "step-parent, two families": 5,
    "two students, one family": 4, "two students, two families": 4,
    "parents and a grandparent, one family": 3, "parents and a grandparent, two families": 3,
    "mother studies, one family": 1.5, "mother studies, two families": 1.5,
    "25 or over with parents, one family": 4, "25 or over with parents, two families": 4,
    "alone or sharing": 8, "partner": 6, "partner and children": 6, "lone parent at home": 5,
    "three generations, lone, one family": 4, "three generations, lone, two families": 3,
    "three generations, couple, one family": 4, "three generations, couple, two families": 2,
    "three generations, couple, partner's parents, one family": 0.7,
    "sister with a child, one family": 2, "care leaver": 2,
    "care leaver with parents, one family": 1.5,
    "self-supported, one family": 1, "self-supported, two families": 1,
}


def situation(homes):
    people, benunits, households = {}, {}, {}
    for i, h in enumerate(homes):
        y, members = str(h.year), []
        for j, u in enumerate(h.units):
            names = [f"h{i}_{n}" for n in u]
            for n, p in u.items():
                people[f"h{i}_{n}"] = {k: {y: v} for k, v in p.items()}
            benunits[f"h{i}_b{j}"] = {"members": names}
            members += names
        hh = {"members": members, "region": {y: h.region}}
        if h.tenure:
            hh["tenure_type"] = {y: h.tenure}
        households[f"h{i}"] = hh
    return dict(people=people, benunits=benunits, households=households)


def compute(src, dst):
    import numpy as np
    import policyengine_uk
    from policyengine_uk import Simulation

    main = "/main/" in policyengine_uk.__file__
    res = []
    for job in json.loads(pathlib.Path(src).read_text()):
        for q in job["situation"]["people"].values():
            if main:
                q.pop("maintenance_loan_self_supported", None)
        sim = Simulation(situation=job["situation"])
        out = {}
        for v in OUT:
            a = np.array(sim.calculate(v, job["year"]))
            out[v] = [str(b) if a.dtype.kind in "OUS" else float(b) for b in a]
        res.append(out)
    pathlib.Path(dst).write_text(json.dumps(dict(at=policyengine_uk.__file__, res=res)))


def both(jobs, tmp):
    root, main = pathlib.Path(__file__).resolve().parents[2], pathlib.Path(tmp) / "main"
    for command in (["fetch", "-q", "--depth", "1", "origin", BASE], ["worktree", "add", "-q", "--detach", str(main), BASE]):
        for _ in range(12):
            if subprocess.run(["git", *command], cwd=root).returncode == 0:
                break
            time.sleep(7)
        else:
            raise RuntimeError(command)
    procs = []
    for name, where in (("main", main), ("new", root)):
        for part in (0, 1):
            src, dst = pathlib.Path(tmp) / f"in{part}.json", pathlib.Path(tmp) / f"{name}{part}.json"
            src.write_text(json.dumps(jobs[part::2]))
            q = subprocess.Popen([sys.executable, __file__, str(src), str(dst)], cwd=where, env=dict(os.environ, PYTHONPATH=str(where)))
            procs.append((name, where, part, dst, q))
    got = dict(main=[None] * len(jobs), new=[None] * len(jobs))
    for name, where, part, dst, q in procs:
        assert q.wait() == 0
        d = json.loads(dst.read_text())
        assert d["at"].startswith(str(where)), d["at"]
        got[name][part::2] = d["res"]
    return got["main"], got["new"]


def steps(income, over, size):
    return math.floor(round((income - over) / size, 6)) if income > over else 0


def law_loan(p, age, cat, income, special):
    k, f = KEYS[cat], p.full_time
    if age >= 60:
        v = p.over_60.max_amount - steps(income, 25000, p.over_60.reduction_per_pound)
        return v if v >= 50 else 0
    if special:
        t = f.taper.entitled_to_benefits
        v = getattr(f.maximum_entitled_to_benefits, k) - steps(min(income, 42875), 25000, getattr(t.first_stage, k)) - steps(income, 42875, getattr(t.second_stage, k))
    else:
        v = getattr(f.maximum, k) - steps(income, 25000, getattr(f.taper.not_entitled, k))
    return max(v, getattr(f.minimum, k))


def describe(h):
    short = lambda k: k.replace("maintenance_loan_", "").replace("_income", "")[:12]
    return " | ".join(";".join(f"{m}:{','.join(f'{short(k)}={v}' for k, v in d.items())}" for m, d in u.items()) for u in h.units)


def test_draw(tmp_path):
    from policyengine_uk import CountryTaxBenefitSystem

    r = random.Random(SEED)
    plan = [("in_HE", False, True, 75), ("in_HE", False, False, 45), ("in_HE", True, True, 25),
            ("education", False, True, 20), ("higher", False, False, 12),
            ("eligible", False, True, 25), ("eligible", True, False, 10), ("eligible+home", False, True, 20),
            ("abroad", False, True, 15), ("clinical", False, False, 8), ("PLA course", False, True, 8), ("CCG full-time", False, False, 10), ("ADG course", False, False, 3)]
    groups = []
    for year in range(2016, 2027):
        for entry, roles, tenure, n in plan:
            kinds = r.choices(list(KINDS), list(KINDS.values()), k=n)
            groups.append((year, entry, roles, [
                draw(k, r, year, r.choice(["NORTH_WEST", "SOUTH_EAST", "WEST_MIDLANDS", "LONDON", "NORTH_EAST"]), entry, roles, tenure) for k in kinds]))
    old, new = both([dict(year=y, situation=situation(h)) for y, _, _, h in groups], tmp_path)
    system = CountryTaxBenefitSystem()
    table, byentry, grants, tags, lines, best, other, errors = {}, {}, {}, Counter(), [], {}, Counter(), {}
    for (year, entry, roles, homes), a, b in zip(groups, old, new):
        p = system.parameters(year).gov.dfe.maintenance_loans
        i = 0
        for h in homes:
            for u in h.units:
                for n, q in u.items():
                    i += 1
                    j = i - 1
                    if n not in h.truth:
                        continue
                    t = h.truth[n]
                    inc = max(0, t["inc"])
                    laws = {}
                    if entry in LOAN:
                        laws["maintenance_loan"] = law_loan(p, q["age"], t["cat"], 0 if t.get("care") and year >= 2026 else inc, b["maintenance_loan_entitled_to_benefits"][j])
                    laws[INC] = inc
                    if q.get("travel_grant_eligible_expenses"):
                        laws["travel_grant"] = max(0, 3000 - 303 - steps(inc, 39796, 8.73))
                    if t.get("kids") and entry in ("in_HE", "education", "higher", "PLA course"):
                        laws["parents_learning_allowance"] = 0 if t["mate"] > 18957.98 else 2024 - max(0, t["mate"] - 14910) / 2
                    if t.get("kids") and entry in ("in_HE", "education", "higher", "CCG full-time"):
                        low, high = (9727, 20107.23) if t["kids"] < 2 else (11118, 28914.47)
                        laws["childcare_grant"] = 0 if t["mate"] > high else 3400 - max(0, t["mate"] - low) if t["mate"] - low < 3400 else 0
                    usual = "usual entry" if entry in ("in_HE", "education", "higher") else entry
                    for v, law in laws.items():
                        x, z = a[v][j], b[v][j]
                        near = abs(z - law) < abs(x - law) - 1
                        far = abs(z - law) > abs(x - law) + 1
                        g = grants.setdefault(v, [0] * 5)
                        for c, yes in enumerate((True, abs(x - law) < 1.5, abs(z - law) < 1.5, near, far)):
                            g[c] += yes
                            if v == "maintenance_loan":
                                table.setdefault(h.kind, [0] * 5)[c] += yes
                                byentry.setdefault(entry + (" roles" if roles else ""), [0] * 5)[c] += yes
                        if v in ("maintenance_loan", "travel_grant", INC):
                            e = errors.setdefault((v[:18], usual), [0, 0, 0, 0, 0])
                            for c, m in enumerate((1, abs(x - law), abs(z - law), near, far)):
                                e[c] += m
                        size = abs(abs(z - law) - abs(x - law))
                        if near or far:
                            best[v, near] = max(best.get((v, near), (0, "")), (round(size), f"{year} {h.kind} {entry}"))
                        off = abs(z - law) >= 1.5
                        if far:
                            tag = "+".join(sorted(h.tags)) or "NONE"
                            word = "FAR" if far else "off"
                            tags[word, v[:18], usual, tag] += 1
                            if tags[word, v[:18], usual, tag] <= (4 if tag == "NONE" else 2 if "apart" in tag or "sister" in tag else 1) or size > 9000:
                                lines.append(f"{word} {v[:8]} {year} {h.region[:5]} {h.tenure} {h.kind} [{entry}{' roles' if roles else ''}] main {x:.0f} new {z:.0f} law {law:.0f}; inc {a[INC][j]:.0f}>{b[INC][j]:.0f}/{inc:.0f} {b[ARR][j][-7:]}/{t['cat'][-7:]} :: {describe(h)}"[:395])
                    for v in ("childcare_grant", "parents_learning_allowance"):
                        if a[v][j] != b[v][j]:
                            kids, mate = t.get("kids", 0), t.get("mate", 0)
                            low, high = (9727, 20107.23) if kids < 2 else (11118, 28914.47)
                            law = (0 if mate > high or not kids else max(0, 3400 - max(0, mate - low))) if v == "childcare_grant" else (0 if mate > 18957.98 or not kids else 2024 - max(0, mate - 14910) / 2)
                            word = "nearer" if abs(b[v][j] - law) < abs(a[v][j] - law) else "FURTHER"
                            other[v[:9], word, f"{a[v][j]:.0f}>{b[v][j]:.0f}", "+".join(sorted(h.tags))[:90]] += 1
    text = [f"seed {SEED}: n, at law main, at law new, nearer, further"]
    text += [f"{v}: {g}" for v, g in grants.items()]
    text += [f"largest {v} {'nearer' if near else 'further'}: {s} ({w})" for (v, near), (s, w) in sorted(best.items())]
    text += [f"ERR {k[0]} {k[1]}: n {e[0]} mean distance {e[1] / e[0]:.0f}>{e[2] / e[0]:.0f} nearer {e[3]} further {e[4]}" for k, e in errors.items()]
    text += [f"E {k}: {t}" for k, t in byentry.items()] + [f"K {k}: {t}" for k, t in sorted(table.items())]
    text += [f"G {n} {k}" for k, n in other.items()]
    text += [f"T {n} {' '.join(k)}"[:300] for k, n in sorted(tags.items(), key=lambda q: -q[1])]
    packed = [""]
    for item in text:
        if len(packed[-1]) + len(item) > 370:
            packed.append("")
        packed[-1] += item + " # "
    pages = "\n".join(packed)
    raise AssertionError("\n" + pages + "\n" + "\n".join(sorted(lines)[:75]))


if __name__ == "__main__":
    compute(*sys.argv[1:3])
