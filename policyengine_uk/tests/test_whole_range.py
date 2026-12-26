"""Throwaway: main, this change and the law on made-up homes. Prints and fails."""

import hashlib
import importlib.util
import json
import pathlib
import random
from collections import Counter

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

HERE = pathlib.Path(__file__).parent
G3 = ["adult_dependants_grant", "parents_learning_allowance", "childcare_grant"]
L0, L1 = "maintenance_loan_household_income", "maintenance_loan_sponsor_income"
GRANTS = [f"{g}_household_income" for g in G3] + [f"{g}_eligible" for g in G3] + G3
AWARDS = ["maintenance_loan", "travel_grant"]
ON_MAIN = not (HERE / "main_maintenance_loan_sponsor_income.py").exists()
E, S, TL, BF = "employment_income", "self_employment_income", "trading_loss", "loss_relief"


# By law (regs 80A and 80B, category A) a student who lives in the parents' home
# has the lower rate, at any age. The model gives some of them the rate for away.
AT_HOME = {"two parents", "one parent", "parents, a young child", "in the family of one parent", "in the family of two parents",
           "two students and their parent", "parents and a grown sibling under 29", "student of 25 or over with parents",
           "one of two parents with a loss", "both parents with a loss", "one parent and the student with a loss",
           "parent with a loss, same family", "two parents and a student with a loss, same family", "two parents, whole range",
           "young couple in the home of the student's parents", "lone parent in the home of her parents",
           "parents with a working child of 17", "study entered as education", "one parent and a lodger under 29"}


def load(name):
    spec = importlib.util.spec_from_file_location(f"m_{name}", HERE / f"main_{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, name)


class MainRule(Reform):
    def apply(self):
        for n in [L0, L1] + [f"{g}_household_income" for g in G3]:
            self.update_variable(load(n))


def student(age, pay, **k):
    trip = {"travel_grant_abroad_placement": True, "travel_grant_eligible_expenses": 3_500}
    return {"age": age, "in_HE": True, "childcare_grant_full_time_student": True, E: pay, **trip, **k}


def other(age, **k):
    return {"age": age, "in_HE": False, E: 0, **k}


# A home: (kind, families, {student (family, place): (people the law counts, children)}, inputs of the home)
def grids():
    pays = [0, 1, 500, *range(2_000, 60_001, 2_000)]
    incomes = range(0, 80_001, 4_000)
    losses = [1, *range(2_500, 60_001, 2_500)]

    def three(kind, pay, own, theirs):
        yield f"couple: {kind}", [[student(30, pay, **own), other(32, **theirs)]], {(0, 0): ([(0, 1)], 0)}, {}
        yield f"parent, apart: {kind}", [[other(48, **theirs)], [student(20, pay, **own)]], {(1, 0): ([(0, 0)], 0)}, {}
        yield f"parent, same family: {kind}", [[other(48, **theirs), student(19, pay, **own)]], {(0, 1): ([(0, 0)], 0)}, {}

    for pay in pays:
        for theirs in ({E: 22_000}, {E: 45_000}):
            yield from three("pay", pay, {}, theirs)
        yield "alone: pay", [[student(30, pay)]], {(0, 0): ([], 0)}, {}
    for x in incomes:
        yield from three("their pay", 12_000, {}, {E: x})
        yield from three("their profits", 12_000, {}, {S: x})
        yield from three("their pension", 12_000, {}, {"private_pension_income": x})
    for loss in losses:
        for pay in (9_000, 30_000, 0):
            yield from three("their loss", pay, {}, {E: 60_000, TL: loss})
            yield from three("their earlier loss", pay, {}, {S: 60_000, BF: loss})
        yield from three("own loss", 12_000, {TL: loss, "savings_interest_income": 6_000}, {E: 30_000})
        yield from three("own earlier loss", 12_000, {BF: loss, S: 20_000}, {E: 30_000})
        yield from three("both losses", 25_000, {TL: loss / 2}, {E: 30_000, S: 20_000, BF: loss / 2, TL: 5_000})
        yield from three("loss equals pay", loss, {}, {E: 60_000, TL: loss})


def m(r, lo, hi):
    return round(r.uniform(lo, hi), 2)


def drawn_income(r, p):
    """Pay 0 to 60,000 or 80,000 is set by the caller; this adds the rest."""
    if r.random() < 0.25:
        p["savings_interest_income"] = m(r, 1, 9_000)
    if r.random() < 0.2:
        p["dividend_income"] = m(r, 1, 12_000)
    if r.random() < 0.15:
        p["property_income"] = m(r, 200, 20_000)
    if r.random() < 0.1:
        p["miscellaneous_income"] = m(r, 200, 5_000)
    if r.random() < 0.08:
        p["statutory_sick_pay"] = m(r, 1, 3_000)
    if r.random() < 0.08:
        p["benefits_in_kind"] = m(r, 1, 6_000)
    if r.random() < 0.15:
        p["employee_pension_contributions"] = m(r, 100, 4_000)
    if r.random() < 0.1:
        p["personal_pension_contributions"] = m(r, 100, 4_000)
    if r.random() < 0.1:
        p["employment_expenses"] = m(r, 1, 900)
    if r.random() < 0.1:
        p["payroll_giving"] = m(r, 1, 400)
    if r.random() < 0.1:
        p["gift_aid"] = m(r, 1, 900)
    x = r.random()
    if x < 0.3:
        p[S] = m(r, 200, 60_000)
    if x < 0.12:
        p[BF] = m(r, 1, 60_000)
    if x < 0.05:
        p["capital_allowances"] = m(r, 1, 10_000)
    if 0.2 < x < 0.4:
        p[TL] = m(r, 1, 60_000)
    return p


def stu(r, lo, hi, **k):
    pay = r.choice([0, m(r, 1, 12_000), m(r, 1, 30_000), m(r, 1, 60_000)])
    return drawn_income(r, student(r.randint(lo, hi), pay, **k))


def old(r, lo, hi, **k):
    return drawn_income(r, other(r.randint(lo, hi), **{E: r.choice([0, m(r, 1, 30_000), m(r, 1, 80_000)]), **k}))


def kids(r, n):
    return [other(r.randint(0, 14), childcare_expenses=m(r, 0, 9_000)) for _ in range(n)]


def drawn(r):
    par = {"is_parent": True}
    n = r.randint(1, 3)
    yield "couple", [[stu(r, 25, 59), old(r, 20, 64)]], {(0, 0): ([(0, 1)], 0)}, {}
    yield "partner listed first", [[old(r, 20, 64), stu(r, 25, 59)]], {(0, 1): ([(0, 0)], 0)}, {}
    yield "couple with children", [[stu(r, 21, 50, **par), old(r, 22, 55, **par), *kids(r, n)]], {(0, 0): ([(0, 1)], n)}, {}
    yield "lone parent", [[stu(r, 20, 50, **par), *kids(r, n)]], {(0, 0): ([], n)}, {}
    yield "partner is a pensioner", [[stu(r, 45, 66), old(r, 67, 80, state_pension_reported=9_500, private_pension_income=m(r, 0, 60_000))]], {(0, 0): ([(0, 1)], 0)}, {}
    yield "student of 60 or over", [[stu(r, 60, 70), old(r, 50, 75)]], {(0, 0): ([(0, 1)], 0)}, {}
    yield "couple under 25", [[stu(r, 18, 24), old(r, 18, 26)]], {(0, 0): ([(0, 1)], 0)}, {}
    yield "two students in a couple", [[stu(r, 25, 45), stu(r, 25, 45)]], {(0, 0): ([(0, 1)], 0), (0, 1): ([(0, 0)], 0)}, {}
    yield "alone", [[stu(r, 25, 59)]], {(0, 0): ([], 0)}, {}
    yield "couple and housemates", [[old(r, 30, 60), old(r, 30, 60), *kids(r, 1)], [stu(r, 25, 59), old(r, 25, 60)]], {(1, 0): ([(1, 1)], 0)}, {}
    yield "student of 25 or over with parents", [[old(r, 55, 64), old(r, 55, 64)], [stu(r, 25, 30)]], {(1, 0): ([], 0)}, {}
    for _ in range(2):
        s = stu(r, 18, 24)
        a = s["age"]
        yield "two parents", [[old(r, a + 20, a + 35), old(r, a + 20, a + 35)], [s]], {(1, 0): ([(0, 0), (0, 1)], 0)}, {}
    s = stu(r, 18, 24)
    a = s["age"]
    yield "one parent", [[old(r, a + 20, a + 35)], [s]], {(1, 0): ([(0, 0)], 0)}, {}
    s = stu(r, 18, 24)
    a = s["age"]
    yield "parents, a young child", [[old(r, a + 20, a + 35, **par), old(r, a + 20, a + 35, **par), *kids(r, n)], [s]], {(1, 0): ([(0, 0), (0, 1)], n)}, {}
    s = stu(r, 18, 19)
    a = s["age"]
    yield "in the family of one parent", [[old(r, a + 20, a + 35), s]], {(0, 1): ([(0, 0)], 0)}, {}
    s = stu(r, 18, 19)
    a = s["age"]
    yield "in the family of two parents", [[old(r, a + 20, a + 35), old(r, a + 20, a + 35), s]], {(0, 2): ([(0, 0), (0, 1)], 0)}, {}
    s, s2 = stu(r, 18, 24), stu(r, 18, 24)
    a = max(s["age"], s2["age"])
    yield "two students and their parent", [[old(r, a + 20, a + 28)], [s], [s2]], {(1, 0): ([(0, 0)], 0), (2, 0): ([(0, 0)], 0)}, {}
    s = stu(r, 18, 24)
    yield "parents and a grown sibling under 29", [[old(r, 45, 53), old(r, 45, 53)], [s], [old(r, 25, 28)]], {(1, 0): ([(0, 0), (0, 1)], 0)}, {}
    # Homes whose parents the model may not count.
    s = stu(r, 18, 20)
    yield "HIDDEN one parent and a sibling of 30 or over", [[old(r, 50, 54)], [s], [old(r, 30, 33)]], {(1, 0): ([(0, 0)], 0)}, {}
    s = stu(r, 18, 24)
    yield "HIDDEN parents 36 to 45 years older", [[old(r, s["age"] + 36, s["age"] + 45), old(r, s["age"] + 36, s["age"] + 45)], [s]], {(1, 0): ([(0, 0), (0, 1)], 0)}, {}
    s = stu(r, 18, 24)
    yield "HIDDEN the home is rented", [[old(r, 44, 53)], [s]], {(1, 0): ([(0, 0)], 0)}, {"tenure_type": r.choice(["RENT_PRIVATELY", "RENT_FROM_COUNCIL"])}
    s = stu(r, 18, 24)
    yield "HIDDEN the parent studies too", [[old(r, 44, 53, in_HE=True), old(r, 44, 53)], [s]], {(1, 0): ([(0, 0), (0, 1)], 0), (0, 0): ([], 0)}, {}
    s = stu(r, 18, 24)
    yield "HIDDEN parents in two families", [[old(r, 48, 53)], [old(r, 44, 47)], [s]], {(2, 0): ([(0, 0), (1, 0)], 0)}, {}
    s = stu(r, 18, 24)
    yield "HIDDEN grandparents and a parent", [[old(r, 70, 75), old(r, 70, 75)], [old(r, 45, 52)], [s]], {(2, 0): ([(1, 0)], 0)}, {}
    s = stu(r, 18, 24)
    yield "HIDDEN the student is entered as the head", [[s], [old(r, 44, 53)]], {(0, 0): ([(1, 0)], 0)}, {}
    yield "no student", [[old(r, 25, 60), old(r, 25, 60), *kids(r, 1)], [old(r, 25, 60)]], {}, {}


REGIONS = ["NORTH_WEST", "LONDON", "SOUTH_EAST", "WEST_MIDLANDS", "NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def build(year, part):
    r = random.Random(f"third round {part} {year}")
    if part == "grid":
        homes = list(grids())
    else:
        homes = [h for _ in range(9) for h in drawn(r)]
    people, bus, houses, about, cases = {}, {}, {}, [], []
    for h, (kind, families, students, inputs) in enumerate(homes):
        place = {}
        for f, family in enumerate(families):
            for n, p in enumerate(family):
                place[f, n] = len(about)
                about.append((kind, p, h))
                people[f"p{h}_{f}_{n}"] = {k: {year: v} for k, v in {**p, "is_household_head": f == n == 0}.items()}
            claims = part != "grid" and r.random() < 0.3
            bus[f"b{h}_{f}"] = {"members": [f"p{h}_{f}_{n}" for n in range(len(family))], "would_claim_uc": {year: claims}, "would_claim_tfc": {year: claims}}
        region = "NORTH_WEST" if part == "grid" else r.choice(REGIONS)
        houses[f"h{h}"] = {"members": [f"p{h}_{f}_{n}" for f, n in place], "region": {year: region}}
        if part != "grid":
            # One tenure that is entered counts as entered for every home.
            grown_up = all(families[f][n]["age"] >= 25 for f, n in students)
            tenure = inputs.get("tenure_type") or (r.choice(["OWNED_OUTRIGHT", "RENT_PRIVATELY"]) if grown_up else "OWNED_WITH_MORTGAGE")
            houses[f"h{h}"]["tenure_type"] = {year: tenure}
        for who, (others, children) in students.items():
            cases.append((place[who], [place[o] for o in others], children, region))
    return {"people": people, "benunits": bus, "households": houses}, about, cases, len(homes)


def digest(simulation, names, year):
    values = np.concatenate([np.asarray(simulation.calculate(v, year)).astype(np.float64) for v in names])
    return hashlib.sha256(values.tobytes()).hexdigest()[:12]


def compare(year, part, out):
    situation, about, cases, homes = build(year, part)
    get = lambda s, v: np.asarray(s.calculate(v, year))
    main = Simulation(situation=situation, **({} if ON_MAIN else {"reform": MainRule}))
    out["homes"] += homes
    out["people"] += len(about)
    out["main grants"] += digest(main, GRANTS, year)
    out["main awards"] += digest(main, [L0, *AWARDS], year)
    if ON_MAIN:
        return
    new = Simulation(situation=situation)
    out["new grants"] += digest(new, GRANTS, year)
    out["grants moved"] += [(year, v) for v in GRANTS if not np.array_equal(get(main, v), get(new, v))]
    out["grants paid"] += int(sum((get(new, g) > 0).sum() for g in G3))
    t = lambda v: get(new, v).astype(float)
    # Step 1 of ITA 2007 s. 23: each component before losses and pension relief.
    trade = np.maximum(0, t(S) - t("capital_allowances") - t("trading_allowance_deduction"))
    step1 = trade + sum(t(f"taxable_{c}_income") for c in ("employment", "pension", "social_security", "property", "savings_interest", "dividend", "miscellaneous"))
    pension = t("employee_pension_contributions") + t("personal_pension_contributions")
    pay = np.maximum(0, t("taxable_employment_income") - t("employment_benefits") - t("benefits_in_kind"))
    law_income = np.zeros(len(about))
    for i, others, children, _ in cases:
        law_income[i] = max(0, max(0, step1[i] - pay[i] - pension[i]) + sum(max(0, step1[j] - pension[j]) for j in others) - 1_130 * children)
    where_ = np.asarray(new.calculate("maintenance_loan_living_arrangement", year))
    names = np.array(["LIVING_WITH_PARENTS", "AWAY_OUTSIDE_LONDON", "AWAY_IN_LONDON"])
    where_ = [str(w) for w in (names[where_] if where_.dtype.kind in "iu" else where_)]
    assert set(where_) <= set(names), set(where_)
    for i, others, _, _ in cases:
        kind = about[i][0]
        if kind in AT_HOME or (kind.startswith("HIDDEN") and others):
            out["rate wrong"][kind] += where_[i] != "LIVING_WITH_PARENTS"
            where_[i] = "LIVING_WITH_PARENTS"
    entered = {n: {**v, L0: {year: float(x)}, "maintenance_loan_living_arrangement": {year: str(w)}} for (n, v), x, w in zip(situation["people"].items(), law_income, where_)}
    law = Simulation(situation={**situation, "people": entered})
    i0, i1 = get(main, L0).astype(float), get(new, L0).astype(float)
    who = {i: (o, c, reg) for i, o, c, reg in cases}
    if (i1 > i0).any():
        out["BAD"].append((year, "income rises", int((i1 > i0).sum())))
    out["incomes moved"] += int((i1 != i0).sum())
    out["household net moved"] += int((np.round(get(new, "household_net_income") - get(main, "household_net_income"), 2) != 0).sum())
    for v in AWARDS:
        a, b, c = (get(x, v).astype(float) for x in (main, new, law))
        for i in np.flatnonzero(a != b):
            kind, p, _ = about[i]
            rise = round(b[i] - a[i], 2)
            if rise < 0 or not p["in_HE"] or not p.get(E) or i not in who:
                out["BAD"].append((year, v, kind, a[i], b[i]))
                continue
            others, _, region = who[i]
            out[f"{v} moved"][kind] += 1
            lo, hi = out[f"{v} range"]
            out[f"{v} range"] = [min(lo, rise), max(hi, rise)]
            out[f"{v} years"][year] += 1
            before, after = abs(a[i] - c[i]), abs(b[i] - c[i])
            out[f"{v} at law"] += int(after < 0.02)
            out[f"{v} closer"] += int(after < before - 0.02)
            if after > before + 0.02:
                counted = not kind.startswith("HIDDEN")
                old_n, old_max, old_pay = out[f"{v} further"].get(kind, (0, 0, 1e9))
                out[f"{v} further"][kind] = (old_n + 1, max(old_max, round(after - before, 2)), min(old_pay, round(i0[i])))
                if counted and len(out["examples"]) < 1:
                    out["examples"].append((year, v, kind, p, [about[j][1] for j in others], a[i], b[i], c[i], i0[i], i1[i], law_income[i]))


def show(tag, out):
    drop = ("grants paid", "main grants", "new grants", "main awards", "maintenance_loan years", "travel_grant years", "travel_grant moved")
    text = json.dumps({k: v for k, v in out.items() if v not in ([], {}) and k not in drop}, default=float, separators=(",", ":"))
    pytest.fail("\n".join(f"@{tag}|" + text[i : i + 385] for i in range(0, len(text), 385)), pytrace=False)


def empty():
    out = dict.fromkeys(["homes", "people", "grants paid", "incomes moved", "household net moved"], 0)
    out.update({k: "" for k in ("main grants", "main awards", "new grants")})
    out.update({"grants moved": [], "BAD": [], "examples": [], "rate wrong": Counter()})
    for v in AWARDS:
        out.update({f"{v} moved": Counter(), f"{v} years": Counter(), f"{v} range": [1e9, 0], f"{v} at law": 0, f"{v} closer": 0, f"{v} further": {}})
    return out


def finish(out):
    for k in ("main grants", "main awards", "new grants"):
        out[k] = hashlib.sha256(out[k].encode()).hexdigest()[:12]
    return out


@pytest.mark.parametrize("start", range(4))
def test_drawn(start):
    out = empty()
    for year in range(2015 + start, 2031, 4):
        compare(year, "drawn", out)
    show(f"d{start}", finish(out))
