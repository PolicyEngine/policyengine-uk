"""Throwaway: 600 made-up homes, 2015 to 2030, against the rule in plain Python."""

import hashlib
import json
import random

import numpy as np
import pytest

from policyengine_uk import Simulation

YEARS = list(range(2015, 2031))
SWITCH = "gov.contrib.conservatives.cb_hitc_household"
PAY = [0, 0, 8_000, 12_570, 20_000, 24_900, 25_000, 25_100, 30_000, 30_200, 35_000]
PAY += [40_000, 45_000, 49_999, 50_000, 50_100, 55_000, 60_000, 60_200, 70_000, 90_000]
SMALL = [0, 0, 100, 200, 5_000, 10_000, 30_000, 65_000, 90_000]
WATCH = (
    "CB_HITC",
    "child_benefit",
    "child_benefit_entitlement",
    "income_tax",
    "adjusted_net_income",
    "net_income",
    "marriage_allowance",
    "is_claimant_or_partner",
    "is_hbai_dependent_child",
    "is_child_or_qualifying_young_person_for_child_benefit",
    "universal_credit",
    "child_tax_credit",
    "housing_benefit",
    "income_support",
    "household_net_income",
    "gov_tax",
    "gov_spending",
)


def person(r, age, pay, pupil=None):
    p = {"age": age, "pay": r.choice(pay), "pupil": False, "begun": None}
    if 16 <= age <= 19:
        p["pupil"] = r.random() < 0.65 if pupil is None else pupil
        if p["pupil"] and age == 19 and r.random() < 0.7:
            p["begun"] = r.choice([17, 18])
    elif age < 16:
        p["pay"] = r.choice([0, 0, 0, 30_000])
    return p


def family(r, kind):
    a = r.randint
    if kind == 0:  # one parent and pupils, some close in age
        kid = a(16, 19)
        f = [person(r, kid + a(13, 30), PAY)]
        f += [person(r, a(16, 19), SMALL, True) for _ in range(a(1, 2))]
    elif kind == 1:  # couple, pupils and younger children
        x = a(34, 60)
        f = [person(r, x, PAY), person(r, x + a(-6, 6), PAY)]
        f += [person(r, a(16, 19), SMALL) for _ in range(a(0, 2))]
        f += [person(r, a(0, 15), SMALL) for _ in range(a(0, 2))]
    elif kind == 2:  # large age gap
        y = a(20, 40)
        f = [person(r, y + a(15, 42), PAY), person(r, y, PAY)]
        f += [person(r, a(0, 19), SMALL) for _ in range(a(1, 2))]
    elif kind == 3:  # three generations
        y = a(34, 48)
        f = [person(r, y + a(17, 35), PAY), person(r, y, PAY)]
        f += [person(r, y + a(-3, 3), PAY)] if r.random() < 0.4 else []
        f += [person(r, a(0, 19), SMALL) for _ in range(a(1, 3))]
    elif kind == 4:  # young couple with a baby
        f = [person(r, a(16, 23), PAY), person(r, a(16, 19), PAY)]
        f += [person(r, a(0, 2), [0])]
    else:  # a grown child
        y = a(38, 60)
        f = [person(r, y, PAY), person(r, a(20, 26), PAY)]
        f += [person(r, a(0, 19), SMALL) for _ in range(a(1, 2))]
    r.shuffle(f)
    return f


def enter(r, f, mode):
    """What the family enters about its members, by the draw's mode."""
    eldest = max(range(len(f)), key=lambda i: f[i]["age"])
    if mode in ("plain", "roles", "heads") and r.random() < 0.4:
        for i, p in enumerate(f):
            if p["age"] >= 22 and (i == eldest or r.random() < 0.5):
                p["is_parent"] = True
    if mode == "roles" and r.random() < 0.5:
        way = r.choice(["all", "true", "false", "pupil"])
        for i, p in enumerate(f):
            role = i == eldest or (p["age"] >= 16 and r.random() < 0.4)
            if way == "all" or (way == "true" and role):
                p["is_claimant_or_partner"] = role
            elif way == "false" and p["age"] < 20:
                p["is_claimant_or_partner"] = False
            elif way == "pupil" and 16 <= p["age"] < 20:
                p["is_claimant_or_partner"] = True


def homes(seed, n, mode):
    r = random.Random(seed)
    out = []
    for h in range(n):
        kinds = [h % 6] + ([r.randrange(6)] if h % 5 == 0 else [])
        out.append([family(r, k) for k in kinds])
        for f in out[-1]:
            enter(r, f, mode)
    if mode == "heads":  # one member of every family is entered as its head
        for home in out:
            for f in home:
                adults = [p for p in f if p["age"] >= 20] or f
                pick = r.choice(adults)
                for p in f:
                    p["is_benunit_head"] = p is pick
    return out


def situation(drawn, wages):
    s = {"people": {}, "benunits": {}, "households": {}}
    regions = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
    for h, home in enumerate(drawn):
        everyone = []
        for k, f in enumerate(home):
            names = [f"p{h}_{k}_{i}" for i in range(len(f))]
            for name, p in zip(names, f):
                school = "POST_SECONDARY" if p["pupil"] else "NOT_IN_EDUCATION"
                if p["age"] < 16:
                    school = "PRIMARY"
                row = {"age": p["age"], "current_education": school}
                row[
                    "employment_income"
                    if wages and p["age"] >= 20
                    else "savings_interest_income"
                ] = p["pay"]
                if p["begun"]:
                    row["age_started_or_accepted_current_education_or_training"] = p[
                        "begun"
                    ]
                for x in ("is_parent", "is_claimant_or_partner", "is_benunit_head"):
                    if x in p:
                        row[x] = p[x]
                s["people"][name] = {v: {y: x for y in YEARS} for v, x in row.items()}
            s["benunits"][f"b{h}_{k}"] = {"members": names}
            everyone += names
        s["households"][f"h{h}"] = {
            "members": everyone,
            "region": {y: regions[h % 4] for y in YEARS},
        }
    return s


def inferred(f):
    """The couple, from the text of is_claimant_or_partner."""
    ages = [p["age"] for p in f]
    n = range(len(f))
    heads = [p.get("is_benunit_head", False) for p in f]
    if not any(heads):
        heads[ages.index(max(ages))] = True
    parent = [p.get("is_parent", False) for p in f]
    has_parent = any(parent[i] and ages[i] >= 16 for i in n)

    def child(i):
        if ages[i] < 16:
            return True
        if heads[i] or parent[i]:
            return False
        return ages[i] < 18 or (ages[i] < 20 and f[i]["pupil"] and has_parent)

    dependent = [child(i) for i in n]
    adults = [i for i in n if not dependent[i]]
    if not adults:
        return set(), dependent
    eldest = lambda who: min(who, key=lambda i: (-ages[i], i))
    claimant = eldest([i for i in adults if heads[i]] or adults)
    parents = [i for i in adults if parent[i] and i != claimant]
    if len(parents) >= 2 and not parent[claimant]:
        return set(sorted(parents, key=lambda i: (-ages[i], i))[:2]), dependent
    gap = [ages[claimant] - x for x in ages]
    unexplained = parent[claimant] and not any(ages[i] < 20 and gap[i] >= 16 for i in n)
    others = [
        i
        for i in adults
        if i != claimant
        and gap[i] < 20
        and not (gap[i] >= 16 and (ages[i] < 20 or unexplained))
    ]
    pool = parents or others
    return {claimant} | ({eldest(pool)} if pool else set()), dependent


def qualifies(p):
    if p["age"] < 16 or p["age"] == 16:
        return True
    return p["age"] <= 19 and p["pupil"] and (p["age"] < 19 or bool(p["begun"]))


def rule(f):
    """The members who count: the wanted rule in plain words."""
    entered = {i for i, p in enumerate(f) if p.get("is_claimant_or_partner")}
    if entered:
        return entered
    couple, dependent = inferred(f)
    if any("is_claimant_or_partner" in p for p in f):
        couple = set()  # the family entered false
    counted = {i for i in range(len(f)) if not dependent[i]}
    eldest = max([f[i]["age"] for i in counted], default=0)
    counted |= {i for i, p in enumerate(f) if p["age"] >= 16 and eldest - p["age"] < 16}
    return {i for i in counted if i in couple or not qualifies(f[i])}


def expected(f, benefit, year):
    counted = rule(f)
    if not counted:
        return 0, set()
    start, step = (60_000, 200) if year >= 2024 else (50_000, 100)
    total = sum(f[i]["pay"] for i in counted)
    points = min(max(total - start, 0) // step, 100)
    charge = points * int(round(float(benefit) * 100) // 100) // 100
    top = max(f[i]["pay"] for i in counted)
    return charge, {i for i in counted if f[i]["pay"] == top}


DRAWS = {"plain": (2670, 300), "roles": (2671, 180), "heads": (2672, 120)}


def simulate(mode, switch, wages=True):
    drawn = homes(*DRAWS[mode], mode)
    reform = {SWITCH: {switch: True}} if switch else None
    return drawn, Simulation(situation=situation(drawn, wages), reform=reform)


@pytest.mark.parametrize("mode", DRAWS)
def test_rule(mode):
    drawn, sim = simulate(mode, "2015-01-01.2030-12-31", wages=False)
    families = [f for home in drawn for f in home]
    wrong, charged, checked, spared, first = 0, 0, 0, 0, []
    for year in YEARS:
        charge = np.asarray(sim.calculate("CB_HITC", year), float)
        benefit = np.asarray(sim.calculate("child_benefit", year), float)
        income = np.asarray(sim.calculate("adjusted_net_income", year), float)
        row = 0
        for b, f in enumerate(families):
            got = charge[row : row + len(f)]
            assert np.allclose(
                income[row : row + len(f)], [p["pay"] for p in f], atol=0.01
            )
            want, payers = expected(f, benefit[b], year)
            paid = set(np.flatnonzero(got).tolist())
            ok = got.sum() == want and len(paid) <= 1 and paid <= payers
            wrong += not ok
            charged += want > 0
            checked += 1
            everyone = sum(p["pay"] for p in f if p["age"] >= 16)
            spared += everyone > sum(f[i]["pay"] for i in rule(f))
            if not ok and len(first) < 4:
                first.append((year, f, got.tolist(), want))
            row += len(f)
    line = f"{mode}: wrong {wrong} of {checked}, charged {charged}, left out {spared}"
    print(line)
    assert wrong == 0, line + " " + repr(first)[:900]


def digests(sim, years):
    out = {}
    for name in WATCH:
        h = hashlib.sha256()
        for year in years:
            h.update(np.asarray(sim.calculate(name, year)).tobytes())
        out[name] = h.hexdigest()[:12]
    return out


MAIN = json.loads(
    '{"roles": {"CB_HITC": "3a435d0e68e1", "child_benefit": "e94502125523", "child_benefit_entitlement": "e94502125523", "income_tax": "f4d3eec89c7e", "adjusted_net_income": "fba5cd086c92", "net_income": "fba5cd086c92", "marriage_allowance": "6c9fafb83fe8", "is_claimant_or_partner": "31a4f9507199", "is_hbai_dependent_child": "83ecebdf07ac", "is_child_or_qualifying_young_person_for_child_benefit": "b668b1084db8", "universal_credit": "6f2c82cf6433", "child_tax_credit": "299407adb3f1", "housing_benefit": "299407adb3f1", "income_support": "299407adb3f1", "household_net_income": "6cb6f506679b", "gov_tax": "e4caa0051e47", "gov_spending": "dc693045eefb"}, "heads": {"CB_HITC": "2065a861337d", "child_benefit": "7d31476b6bf1", "child_benefit_entitlement": "7d31476b6bf1", "income_tax": "4c29ebbb1d06", "adjusted_net_income": "da7173f40699", "net_income": "da7173f40699", "marriage_allowance": "969266a680a9", "is_claimant_or_partner": "bf814a4bda84", "is_hbai_dependent_child": "92d46cd19789", "is_child_or_qualifying_young_person_for_child_benefit": "d27259d7d0c9", "universal_credit": "6236da91d0cb", "child_tax_credit": "2d07a41ae992", "housing_benefit": "2d07a41ae992", "income_support": "2d07a41ae992", "household_net_income": "8e425283ce5a", "gov_tax": "0c83ee282288", "gov_spending": "24e3f5c700b5"}, "plain": {"CB_HITC": "13f72a957766", "child_benefit": "43a1ee51250a", "child_benefit_entitlement": "43a1ee51250a", "income_tax": "d6255941a933", "adjusted_net_income": "7c7d86a3b3f5", "net_income": "7c7d86a3b3f5", "marriage_allowance": "f48e2b937f46", "is_claimant_or_partner": "88c7a94aea9b", "is_hbai_dependent_child": "db19205345b9", "is_child_or_qualifying_young_person_for_child_benefit": "f4545935c2ad", "universal_credit": "1c626f0dd357", "child_tax_credit": "46e2096b9079", "housing_benefit": "46e2096b9079", "income_support": "46e2096b9079", "household_net_income": "2ed22aa7a4c4", "gov_tax": "70816a9f16c9", "gov_spending": "cd402f12406d"}}'
)


@pytest.mark.parametrize("mode", DRAWS)
def test_without_the_switch_as_on_main(mode):
    got = digests(simulate(mode, None)[1], YEARS)
    assert MAIN.get(mode) == got, "DIGEST " + json.dumps({mode: got})


@pytest.mark.parametrize("mode", DRAWS)
def test_outside_the_switched_year(mode):
    _, off = simulate(mode, None)
    _, on = simulate(mode, "2026-01-01.2026-12-31")
    for year in (2015, 2020, 2024, 2025, 2027, 2028, 2030):
        for name in WATCH:
            a, b = (np.asarray(s.calculate(name, year)) for s in (off, on))
            assert a.tobytes() == b.tobytes(), (name, year)
