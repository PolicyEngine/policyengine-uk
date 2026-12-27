"""Throwaway comparison of main with a change. Not for merging. Made-up homes."""

import json
import os
import pathlib
import random
import subprocess
import sys

BASE = "9e94c2bda1b2dcdc66d89007a79bdd4ea5d82762"
SEED = int(os.environ.get("ZZ_SEED", "90817"))
OUT = [
    "maintenance_loan", "maintenance_loan_household_income",
    "maintenance_loan_living_arrangement", "travel_grant",
    "parents_learning_allowance", "childcare_grant", "adult_dependants_grant",
    "maintenance_loan_entitled_to_benefits", "household_net_income", "income_tax",
]
HOMECAT, LONDON, AWAY = "LIVING_WITH_PARENTS", "AWAY_IN_LONDON", "AWAY_OUTSIDE_LONDON"


class Home:
    def __init__(self, kind, r, year, region):
        self.kind, self.r, self.year, self.region = kind, r, year, region
        self.units, self.tenure, self.truth = [], None, {}

    def add(self, unit, name, age, **x):
        while len(self.units) <= unit:
            self.units.append({})
        self.units[unit][name] = dict(age=int(age), **x)


def gauss(r, mu, sd, lo, hi):
    return int(min(hi, max(lo, round(r.gauss(mu, sd)))))


def money(r, a, b, step=1):
    return r.randrange(int(a), int(b), step)


def adult_income(r, x):
    """Adds inputs, and returns the Step 1 income less relieved pension payments."""
    k = r.random()
    total = 0
    if k < 0.12:
        return 0
    pay = r.choice([money(r, 8_000, 25_000), money(r, 18_000, 45_000), money(r, 25_000, 80_000)])
    if k < 0.24:
        x["self_employment_income"] = pay
    else:
        x["employment_income"] = pay
    total += pay
    if r.random() < 0.15:
        x["savings_interest_income"] = i = money(r, 50, 4_000)
        total += i
    if r.random() < 0.08:
        x["dividend_income"] = i = money(r, 100, 9_000)
        total += i
    if r.random() < 0.2:
        x["personal_pension_contributions"] = i = int(pay * r.uniform(0.02, 0.12))
        total -= i
    elif r.random() < 0.3 and "employment_income" in x:
        x["employee_pension_contributions"] = i = int(pay * r.uniform(0.02, 0.09))
        total -= i
    return total


def student_inputs(r, age):
    x = dict(in_HE=True)
    other = 0
    if r.random() < 0.6:
        x["employment_income"] = money(r, 500, 14_000) if age < 25 else money(r, 1_000, 30_000)
    if r.random() < 0.1:
        x["savings_interest_income"] = other = money(r, 20, 2_500)
    if r.random() < 0.2:
        x["travel_grant_abroad_placement"] = True
        x["travel_grant_eligible_expenses"] = 3_000
    return x, other


def tenure(r):
    k = r.random()
    if k < 0.35:
        return None
    return r.choices(["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE", "RENT_PRIVATELY", "RENT_FROM_COUNCIL", "RENT_FROM_HA"], [25, 30, 22, 13, 10])[0]


def parents(h, unit, age, lone, students=1):
    """The parents and the other children of a student of `age`."""
    r = h.r
    mum = age + gauss(r, 29, 5.5, 16, 45)
    total = 0
    x = {}
    total += adult_income(r, x)
    h.add(unit, "p1", mum, **x)
    if not lone:
        x = {}
        total += adult_income(r, x)
        h.add(unit, "p2", max(age + 17, mum + gauss(r, 2, 4, -8, 15)), **x)
    kids = 0
    for i in range(r.choices([0, 1, 2, 3], [40, 38, 16, 6])[0]):
        a = age + r.choice([-12, -9, -6, -4, -3, -2, 2, 3, 5, 7])
        if mum - a < 16 or a < 0:
            continue
        if a < 16:
            h.add(unit, f"kid{i}", a)
            kids += 1
        elif a < 18:
            h.add(unit, f"kid{i}", a)
            kids += 1
        else:
            k = r.random()
            if k < 0.6:
                h.add(unit, f"kid{i}", a, employment_income=money(r, 12_000, 30_000))
            elif k < 0.8:
                h.add(unit, f"kid{i}", a, in_HE=True)
                kids += 1
            else:
                h.add(unit, f"kid{i}", a)
                kids += 1
    if r.random() < 0.3 and kids:
        for name in ("p1", "p2"):
            if name in h.units[unit]:
                h.units[unit][name]["is_parent"] = True
    return total, kids


def draw(kind, r, year, region):
    h = Home(kind, r, year, region)
    h.tenure = tenure(r)
    young = r.choices(range(18, 25), [14, 22, 22, 16, 11, 8, 7])[0]
    away = LONDON if region == "LONDON" else AWAY
    if kind in ("one family, two parents", "one family, lone parent", "own family, two parents", "own family, lone parent"):
        one = kind.startswith("one")
        total, kids = parents(h, 0, young, "lone" in kind)
        x, other = student_inputs(r, young)
        h.add(0 if one else 1, "s", young, **x)
        h.truth["s"] = (HOMECAT, max(0, total + other - 1130 * kids))
    elif kind == "two students":
        one = r.random() < 0.6
        total, kids = parents(h, 0, young, r.random() < 0.3)
        x, o1 = student_inputs(r, young)
        h.add(0 if one else 1, "s", young, **x)
        x, o2 = student_inputs(r, young)
        h.add(0 if one else 2, "s2", max(18, young - r.choice([0, 1, 2])), **x)
        h.truth["s"] = (HOMECAT, max(0, total + o1 - 1130 * (kids + 1)))
        h.truth["s2"] = (HOMECAT, max(0, total + o2 - 1130 * (kids + 1)))
    elif kind == "25+ with parents":
        age = r.randrange(25, 38)
        one = r.random() < 0.3
        mum = age + gauss(r, 29, 5.5, 20, 42)
        x = {}
        adult_income(r, x)
        h.add(0, "p1", mum, **x)
        if r.random() < 0.65:
            x = {}
            adult_income(r, x)
            h.add(0, "p2", max(mum + gauss(r, 2, 4, -8, 15), age + 20), **x)
        x, other = student_inputs(r, age)
        h.add(0 if one else 1, "s", age, **x)
        h.truth["s"] = (HOMECAT, other)
    elif kind == "alone 25+":
        age = r.randrange(25, 58)
        x, other = student_inputs(r, age)
        h.add(0, "s", age, **x)
        h.truth["s"] = (away, other)
    elif kind == "couple":
        age = r.randrange(21, 50)
        x, other = student_inputs(r, age)
        h.add(0, "s", age, **x)
        x = {}
        total = adult_income(r, x)
        h.add(0, "partner", max(19, age + gauss(r, 1, 4, -10, 12)), **x)
        h.truth["s"] = (away, max(0, total + other))
    elif kind == "couple with children":
        age = r.randrange(23, 50)
        x, other = student_inputs(r, age)
        h.add(0, "s", age, is_parent=True, **x)
        x = {}
        total = adult_income(r, x)
        h.add(0, "partner", max(20, age + gauss(r, 1, 4, -10, 12)), is_parent=True, **x)
        n = r.choice([1, 1, 2, 3])
        for i in range(n):
            h.add(0, f"kid{i}", r.randrange(0, min(17, age - 18)))
        h.truth["s"] = (away, max(0, total + other - 1130 * n))
    elif kind == "lone parent, own home":
        age = r.randrange(20, 48)
        x, other = student_inputs(r, age)
        h.add(0, "s", age, is_parent=True, **x)
        n = r.choice([1, 1, 2, 3])
        for i in range(n):
            h.add(0, f"kid{i}", r.randrange(0, min(17, age - 17)))
        h.truth["s"] = (away, max(0, other - 1130 * n))
    elif kind == "lone parent with her parents":
        age = r.randrange(19, 34)
        one = r.random() < 0.3
        mum = age + gauss(r, 27, 5, 18, 40)
        x = {}
        adult_income(r, x)
        h.add(0, "p1", mum, **x)
        if r.random() < 0.6:
            x = {}
            adult_income(r, x)
            h.add(0, "p2", max(mum + gauss(r, 2, 4, -6, 12), age + 18), **x)
        x, other = student_inputs(r, age)
        u = 0 if one else 1
        h.add(u, "s", age, is_parent=True, **x)
        h.add(u, "kid", r.randrange(0, min(12, age - 16)))
        h.truth["s"] = (HOMECAT, max(0, other - 1130))
    elif kind == "flat share":
        h.tenure = "RENT_PRIVATELY"
        age = r.randrange(18, 30)
        x, other = student_inputs(r, age)
        h.add(0, "s", age, **x)
        for i in range(r.choice([1, 2, 3])):
            y = dict(in_HE=True) if r.random() < 0.4 else dict(employment_income=money(r, 12_000, 40_000))
            h.add(i + 1, f"mate{i}", max(18, age + gauss(r, 2, 6, -6, 22)), **y)
        h.truth["s"] = (away, other)
    elif kind == "student parent of a student":
        total, kids = parents(h, 0, young, True)
        h.units[0]["p1"]["in_HE"] = True
        gross = total
        x, other = student_inputs(r, young)
        h.add(0 if r.random() < 0.5 else 1, "s", young, **x)
        h.truth["s"] = (HOMECAT, max(0, max(0, gross - 1130) + other - 1130 * kids))
    else:
        raise ValueError(kind)
    if r.random() < 0.15:  # Everyone's role is entered.
        for u in h.units:
            for n, p in u.items():
                claims = n in ("p1", "p2", "partner") or n.startswith("mate") or (
                    n in ("s", "s2") and not any(m in u for m in ("p1", "p2")))
                p["is_claimant_or_partner"] = claims
        h.roles = True
    return h


ORDINARY = {
    "one family, two parents": 24, "one family, lone parent": 11,
    "own family, two parents": 16, "own family, lone parent": 8,
    "two students": 6, "25+ with parents": 6, "alone 25+": 7, "couple": 6,
    "couple with children": 5, "lone parent, own home": 5,
    "lone parent with her parents": 2, "flat share": 3, "student parent of a student": 1,
}
ENG = ["NORTH_WEST", "SOUTH_EAST", "WEST_MIDLANDS", "LONDON", "NORTH_EAST"]


def situation(homes, entered):
    people, benunits, households = {}, {}, {}
    for i, h in enumerate(homes):
        y = str(h.year)
        members = []
        for j, u in enumerate(h.units):
            names = [f"h{i}_{n}" for n in u]
            for n, p in u.items():
                q = dict(p)
                if entered and n in h.truth:
                    q["maintenance_loan_living_arrangement"] = h.truth[n][0]
                people[f"h{i}_{n}"] = {k: {y: v} for k, v in q.items()}
            benunits[f"h{i}_b{j}"] = {"members": names}
            members += names
        hh = {"members": members, "region": {y: h.region}}
        if h.tenure:
            hh["tenure_type"] = {y: h.tenure}
        households[f"h{i}"] = hh
    return dict(people=people, benunits=benunits, households=households)


def compute(path):
    import numpy as np
    from policyengine_uk import Simulation

    jobs = json.loads(pathlib.Path(path).read_text())
    res = []
    is_main = str(sys.path[0:3]).find("/main") > 0 or "/main/" in __import__("policyengine_uk").__file__
    for job in jobs:
        if is_main:
            for q in job["situation"]["people"].values():
                q.pop("maintenance_loan_self_supported", None)
        sim = Simulation(situation=job["situation"])
        y = job["year"]
        n = len(job["situation"]["people"])
        out = {}
        for v in OUT:
            a = np.array(sim.calculate(v, y, map_to="person") if v == "household_net_income" else sim.calculate(v, y))
            out[v] = [str(b) if a.dtype.kind in "OUS" else float(b) for b in a]
            assert len(out[v]) == n
        res.append(out)
    import policyengine_uk
    pathlib.Path(sys.argv[2]).write_text(json.dumps(dict(at=policyengine_uk.__file__, res=res)))


def law_loan(p, over60, category, income, special):
    import math

    key = {HOMECAT: "living_with_parents", LONDON: "away_in_london", AWAY: "away_outside_london"}[category]
    f = p.full_time

    def steps(lo, hi, size):
        return math.floor(round((min(income, hi) - lo) / size, 6)) if income > lo else 0

    if over60:
        q = p.over_60
        v = q.max_amount - steps(25_000, 1e12, q.reduction_per_pound)
        return 0 if v < 50 else v
    if special:
        x = getattr(f.maximum_entitled_to_benefits, key)
        t = f.taper.entitled_to_benefits
        x -= steps(25_000, 42_875, getattr(t.first_stage, key)) + steps(42_875, 1e12, getattr(t.second_stage, key))
    else:
        x = getattr(f.maximum, key) - steps(25_000, 1e12, getattr(f.taper.not_entitled, key))
    return max(x, getattr(f.minimum, key))


def both(jobs, tmp):
    root = pathlib.Path(__file__).resolve().parents[2]
    main = pathlib.Path(tmp) / "main"
    import time

    for command in (["fetch", "-q", "--depth", "1", "origin", BASE], ["worktree", "add", "-q", "--detach", str(main), BASE]):
        for _ in range(12):
            if subprocess.run(["git", *command], cwd=root).returncode == 0:
                break
            time.sleep(7)
        else:
            raise RuntimeError(command)
    (pathlib.Path(tmp) / "jobs.json").write_text(json.dumps(jobs))
    jobs_split = [jobs[0::2], jobs[1::2]]
    procs, files = [], []
    for name, where in (("main", main), ("new", root)):
        for part, chunk in enumerate(jobs_split):
            src = pathlib.Path(tmp) / f"in{part}.json"
            src.write_text(json.dumps(chunk))
            dst = pathlib.Path(tmp) / f"{name}{part}.json"
            env = dict(os.environ, PYTHONPATH=str(where))
            procs.append(subprocess.Popen([sys.executable, __file__, str(src), str(dst)], cwd=where, env=env))
            files.append((name, where, dst))
    for q in procs:
        assert q.wait() == 0
    got = {"main": [None] * len(jobs), "new": [None] * len(jobs)}
    for number, (name, where, dst) in enumerate(files):
        d = json.loads(dst.read_text())
        assert d["at"].startswith(str(where)), d["at"]
        got[name][number % 2 :: 2] = d["res"]
    return got["main"], got["new"]


def test_compare(tmp_path):
    from policyengine_uk import CountryTaxBenefitSystem

    r = random.Random(SEED)
    groups = []
    for year in range(2016, 2027):
        for entered in (False, True):
            homes = []
            for _ in range(240 if not entered else 45):
                kind = r.choices(list(ORDINARY), list(ORDINARY.values()))[0]
                homes.append(draw(kind, r, year, r.choice(ENG)))
            for roles in (False, True):
                for has_tenure in (False, True):
                    part = [h for h in homes if hasattr(h, "roles") == roles and bool(h.tenure) == has_tenure]
                    if part:
                        groups.append((year, entered, part))
    for year in range(2015, 2031):
        homes = [
            draw(r.choice(list(ORDINARY)), r, year, r.choice(["SCOTLAND", "WALES", "NORTHERN_IRELAND"]))
            for _ in range(24)
        ]
        groups.append((year, None, homes))
    jobs = [dict(year=y, situation=situation(h, bool(e))) for y, e, h in groups]
    old, new = both(jobs, tmp_path)
    system = CountryTaxBenefitSystem()
    table, lines, moved_other, moved_people = {}, [], 0, 0
    shown = {}
    for (year, entered, homes), a, b in zip(groups, old, new):
        p = system.parameters(year).gov.dfe.maintenance_loans
        i = 0
        for h in homes:
            for u in h.units:
                for n, q in u.items():
                    moves = [v for v in OUT if a[v][i] != b[v][i] and (isinstance(a[v][i], str) or abs(a[v][i] - b[v][i]) > 0.01)]
                    if entered is None:
                        moved_other += bool(moves)
                    elif n not in h.truth:
                        student = q.get("in_HE")
                        moves = [v for v in moves if v != "household_net_income"]
                        if moves and not student:
                            moved_people += 1
                    else:
                        cat, inc = h.truth[n]
                        law = law_loan(p, q["age"] >= 60, cat, inc, b["maintenance_loan_entitled_to_benefits"][i])
                        x, z = a["maintenance_loan"][i], b["maintenance_loan"][i]
                        key = (h.kind + (" [entered]" if entered else ""))
                        t = table.setdefault(key, [0] * 6)
                        t[0] += 1
                        t[1] += abs(x - law) < 1.5
                        t[2] += abs(z - law) < 1.5
                        near, far = abs(z - law) < abs(x - law) - 0.5, abs(z - law) > abs(x - law) + 0.5
                        t[3] += near
                        t[4] += far
                        if q.get("travel_grant_eligible_expenses"):
                            law_t = max(0, 3000 - 303 - max(0, inc - 39_796) / 8.73)
                            t[5] += abs(b["travel_grant"][i] - law_t) > abs(a["travel_grant"][i] - law_t) + 1
                        if far or abs(z - law) >= 1.5:
                            tag = "FAR" if far else "off"
                            c = shown.setdefault((tag, key), 0)
                            shown[(tag, key)] += 1
                            if c < (6 if far else 2):
                                desc = " | ".join(
                                    ";".join(f"{m}:{','.join(f'{k[:14]}={v}' for k, v in d.items())}" for m, d in un.items())
                                    for un in h.units)
                                lines.append(f"{tag} {year} {h.region[:6]} {h.tenure} {key}: main {x:.0f} new {z:.0f} law {law:.0f} inc {b['maintenance_loan_household_income'][i]:.0f}/{inc} cat {b['maintenance_loan_living_arrangement'][i][-7:]}/{cat[-7:]} :: {desc}"[:390])
                    i += 1
    text = [f"seed {SEED}  kind: n, at law main, at law new, nearer, further, travel further"]
    tot = [0] * 6
    for k, t in sorted(table.items()):
        text.append(f"{k}: {t}")
        tot = [m + n for m, n in zip(tot, t)]
    text.append(f"ALL {tot}; other nations moved {moved_other}; non-students moved {moved_people}")
    lines.sort()
    raise AssertionError("\n" + "\n".join(text + lines[:45]))


if __name__ == "__main__":
    compute(sys.argv[1])
