"""Throwaway: drawn homes against a rule worked by hand from SI 2002/1792, Schedule II.

Facts are drawn first. The rule reads the facts alone, and the entries are made from
the facts."""

import random

import pytest

from policyengine_uk import Simulation

W = 52
# The regulation's text each April: outside work, then (limit, deduction).
LAW = {
    2015: "14.55 129:33.40 189:45.85 246:75.05 328:85.45 408:93.80",
    2016: "14.65 133:33.65 195:46.20 253:75.60 338:86.10 420:94.50",
    2017: "14.80 136:34.00 200:46.65 259:76.35 346:86.95 430:95.45",
    2018: "15.25 139:35.00 204:48.05 265:78.65 354:89.55 439:98.30",
    2019: "15.60 143:35.85 209:49.20 272:80.55 363:91.70 451:100.65",
    2020: "15.85 149:36.45 217:50.05 283:81.90 377:93.25 469:102.35",
    2021: "15.95 149:36.65 217:50.30 283:82.30 377:93.70 469:102.85",
    2022: "16.45 154:37.80 224:51.85 292:84.85 389:96.60 484:106.05",
    2023: "18.10 162:41.60 236:57.10 308:93.40 410:106.35 511:116.75",
    2024: "19.30 176:44.40 256:60.95 334:99.65 445:113.50 554:124.55",
    2025: "19.65 183:45.15 266:62.00 348:101.35 463:115.45 577:126.65",
    2026: "20.40 192:46.85 279:64.35 365:105.20 485:119.85 605:131.45",
}


def pence(text):
    pounds, _, rest = text.partition(".")
    return int(pounds) * 100 + int((rest + "00")[:2])


BANDS = {}
for year, line in LAW.items():
    lowest, *others = line.split()
    BANDS[year] = [(0, pence(lowest))] + [
        (int(o.split(":")[0]) * 100, pence(o.split(":")[1])) for o in others
    ]
NATIONS = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
INCOMES = [
    "savings_interest_income",
    "private_pension_income",
    "dividend_income",
    "property_income",
    "miscellaneous_income",
]


# --- the facts ---------------------------------------------------------------
def adult(r, year, kind, lo=25, hi=60):
    """yearly pence of income by name, hours and status"""
    a = {"age": r.randint(lo, hi), "status": kind, "hours": 0, "income": {}, "component": None}
    if kind == "worker":
        a["hours"] = r.choice([15, 15.9, 16, 16, 24, 37, 37])
        a["income"]["employment_income"] = r.randint(3000, 70000) * W
    elif kind == "part":
        a["hours"] = r.choice([4, 8, 15])
        a["income"]["employment_income"] = r.randint(2000, 12000) * W
    elif kind == "old":
        a["age"] = r.randint(70, 85)
        a["income"]["state_pension"] = r.choice([15000, 30000]) * W
    elif kind == "old_pc":
        a["age"] = r.randint(70, 85)
        a["income"]["pension_credit_reported"] = 2000 * W
    elif kind == "esa":
        a["income"]["esa_income_reported"] = 13000 * W
        a["component"] = r.choice([None, True, True, False])
    elif kind in ("jsa", "is", "uc"):
        name = {"jsa": "jsa_income", "is": "income_support", "uc": "universal_credit"}[kind]
        a["income"][f"{name}_reported"] = 7000 * W
        if kind == "uc" and r.random() < 0.4:
            a["hours"] = 8
            a["income"]["employment_income"] = 9000 * W
    return a


def total(people):
    return sum(sum(a["income"].values()) for a in people)


def on_a_limit(r, year, people):
    """Move the wage so that the family's income is on a limit or beside it."""
    worker = people[0]
    if r.random() < 0.6:
        extra = r.sample(INCOMES[:4], r.choice([1, 2, 3]))
        for name in extra:
            r.choice(people)["income"][name] = r.randint(101, 60000)
    rest = total(people) - worker["income"]["employment_income"]
    limits = [limit * W for limit, _ in BANDS[year][1:]]
    r.shuffle(limits)
    for limit in limits:
        if limit - rest > 100000:
            worker["income"]["employment_income"] = (
                limit - rest + r.choice([-52, -1, 0, 0, 0, 1, 52])
            )
            return


def draw(r, year):
    home = {"year": year, "nation": r.choice(NATIONS), "owners": [], "others": []}
    # Homes that enter the same calculated inputs share a simulation.
    routes = r.choice([["boarder", "lodger"], ["personal"], ["family", "balance"], ["flag"]])
    home["route"] = routes[0]
    for _ in range(r.choice([1, 1, 1, 2])):
        two = r.random() < 0.3
        owner = {
            "ages": [r.randint(70, 88) for _ in range(1 + two)],
            "costs": r.choice([1500, 6000, 15000, 15000, 25000, 33333]) * W,
            "blind": r.random() < 0.05,
            "children": [],
        }
        if r.random() < 0.3:
            kind = r.choice(["worker", "idle", "esa", "jsa", "student"])
            child = adult(r, year, kind, 18, 27)
            owner["children"].append(child)
        home["owners"].append(owner)
    for _ in range(r.choice([0, 1, 1, 1, 2, 2])):
        first = r.choice(
            ["worker"] * 6 + ["idle", "idle", "part", "old", "old_pc", "esa", "esa", "jsa", "is", "uc", "student"]
        )
        young = first in ("esa", "jsa", "is", "uc", "student", "idle") and r.random() < 0.7
        people = [adult(r, year, first, *((18, 26) if young else (28, 60)))]
        if first in ("worker", "idle", "esa", "old", "old_pc") and r.random() < 0.5:
            second = {"worker": ["part", "idle", "part"], "old": ["old"], "old_pc": ["old"]}.get(first, ["idle"])
            people.append(adult(r, year, r.choice(second), 28, 60))
        if first == "worker" and year in BANDS and r.random() < 0.7:
            on_a_limit(r, year, people)
        group = {
            "people": people,
            "child": adult(r, year, r.choice(["idle", "worker"]), 21, 26)
            if people[0]["age"] >= 45 and r.random() < 0.3
            else None,
            "relative": r.random() < 0.5,  # of the householder and of every owner
            "commercial": r.random() < 0.7,
            "pays": r.choice(["nobody", "owner", "owner", "owner"] + ["landlord"] * (routes[0] == "personal")),
            "route": r.choice(routes),
            "lives_with": r.choice([None, None, None, 0, 1]) if len(home["owners"]) == 2 else None,
            "head": False,
        }
        home["others"].append(group)
    if home["others"] and r.random() < 0.3:
        group = r.choice(home["others"])
        # The model takes the householder to be the head, and the head pays
        # nobody in the home unless an entry says so.
        if group["pays"] == "nobody" or (
            group["pays"] == "owner"
            and (group["relative"] or not group["commercial"])
            and group["route"] != "flag"
        ):
            if group["lives_with"] is None:
                group["head"] = True
    return home


# --- the law -----------------------------------------------------------------
def person_exempt(a, year, in_family_of_their_own, first):
    """14(7), for one person"""
    if a["status"] == "student" or a["status"] == "old_pc":
        return True
    if a["age"] >= 25:
        return False
    if a["status"] in ("jsa", "is"):
        return True
    if a["status"] == "esa":
        # (g): out unless the award includes the support component. In 2026-27
        # and later the model moves the award to Universal Credit.
        return a["component"] is not True or (year >= 2026 and in_family_of_their_own)
    earns = a["income"].get("employment_income", 0) > 0
    if a["status"] == "uc":
        return not earns
    # (h): the model finds a workless adult in a family of their own entitled.
    return in_family_of_their_own and not earns


def amount(people, year):
    """14(1) to (4): the weekly deduction in pence for a single adult or a couple"""
    income = total(people)
    best = 0
    for a in people:
        if a["age"] < 18 or a["exempt"]:
            continue
        mine = BANDS[year][0][1]
        if a["hours"] >= 16 and a["status"] not in ("jsa", "is"):
            for limit, deduction in BANDS[year]:
                if income >= limit * W:
                    mine = deduction
        best = max(best, mine)
    return best


def rule(home):
    year, owners = home["year"], home["owners"]
    bills = []  # (weekly pence, owners who bear it)
    everyone = list(range(len(owners)))
    for number, owner in enumerate(owners):
        for child in owner["children"]:
            child["exempt"] = person_exempt(child, year, False, True)
            # 1(5)(a): not of the parent while under 20
            bears = [n for n in everyone if n != number or child["age"] >= 20]
            bills.append((amount([child], year), bears))
    for group in home["others"]:
        lives = everyone if group["lives_with"] is None else [group["lives_with"]]
        # 1(6)(a) and (c), 1(8)
        if group["pays"] == "landlord":
            continue
        if group["pays"] == "owner" and group["commercial"] and not group["relative"]:
            continue
        for a in group["people"]:
            a["exempt"] = person_exempt(a, year, True, True)
        bills.append((amount(group["people"], year), lives))
        if group["child"]:
            group["child"]["exempt"] = person_exempt(group["child"], year, False, True)
            bills.append((amount([group["child"]], year), lives))
    result = []
    for number, owner in enumerate(owners):
        taken = 0
        for weekly, bears in bills:
            if number in bears:
                share = sum(owners[n]["costs"] for n in bears)
                taken += (2 * weekly * owner["costs"] + share) // (2 * share)
        costs = -(-owner["costs"] // W)
        result.append(costs if owner["blind"] else max(0, costs - taken))
    return result


# --- the entries -------------------------------------------------------------
def entries(a, claimant, head=False):
    out = {"age": a["age"], "is_claimant_or_partner": claimant, "weekly_hours": a["hours"]}
    out.update({name: value / 100 for name, value in a["income"].items()})
    if head:
        out["is_household_head"] = True
    if a["component"] is not None:
        out["esa_includes_support_component"] = a["component"]
    if a["status"] == "student":
        out["in_HE"] = True
    out["current_education"] = "NOT_IN_EDUCATION"
    return out


def add_home(home, tag, people, units, flats):
    year = home["year"]
    members_here = []
    head_elsewhere = any(g["head"] for g in home["others"])

    def add(name, members, **inputs):
        names = []
        for number, person in enumerate(members):
            names.append(f"{tag}{name}{number}")
            people[names[-1]] = person
        members_here.extend(names)
        units[tag + name] = {"members": names, **inputs}

    for number, owner in enumerate(home["owners"]):
        members = [
            {
                "age": age,
                "is_claimant_or_partner": True,
                "state_pension": 9000.0,
                "is_household_head": number == place == 0 and not head_elsewhere,
                "is_blind": owner["blind"] and place == 0,
            }
            for place, age in enumerate(owner["ages"])
        ]
        members += [entries(child, False) for child in owner["children"]]
        add(
            f"owner{number}_",
            members,
            claims_all_entitled_benefits=True,
            pension_credit_eligible_housing_costs=owner["costs"] / 100,
        )
    for number, group in enumerate(home["others"]):
        members = [entries(a, True, group["head"] and not k) for k, a in enumerate(group["people"])]
        inputs = {"claims_all_entitled_benefits": False, "would_claim_pc": False}
        if any(a["status"] == "worker" for a in group["people"]):
            inputs.update(would_claim_uc=False, would_claim_WTC=False, would_claim_CTC=False)
        payer = members[-1] if len(members) > 1 and number % 2 else members[0]
        if group["pays"] == "landlord":
            payer["personal_rent"] = 80 * W
        elif group["pays"] == "owner":
            route, board = group["route"], 50 * W
            if route in ("boarder", "balance"):
                payer["rent_paid_as_boarder"] = board
            if route == "lodger":
                payer["rent_paid_as_lodger"] = board
            if route == "personal":
                payer["personal_rent"] = board
            if route == "family":
                inputs["benunit_rent"] = board
            if route == "balance":
                inputs["benunit_rent"] = board + 520
            if route == "flag":
                payer["pays_rent_to_householder"] = True
            if group["relative"]:
                payer["householder_relationship"] = "PARENT" if number else "CLOSE_RELATIVE"
            if not group["commercial"]:
                for person in members:
                    person["householder_rent_agreement_type"] = "NON_COMMERCIAL"
        if group["lives_with"] is not None:
            inputs["non_dependant_normally_resides_with"] = [
                "HOUSEHOLD_HEAD_FAMILY",
                "OTHER_JOINT_OCCUPIERS",
            ][group["lives_with"]]
        if group["child"]:
            members.append(entries(group["child"], False))
        add(f"other{number}_", members, **inputs)

    flats[tag] = {
        "members": members_here,
        "country": home["nation"],
        "tenure_type": "OWNED_OUTRIGHT",
    }


def simulation(homes, year):
    people, units, flats = {}, {}, {}
    for number, home in enumerate(homes):
        add_home(home, f"h{number}_", people, units, flats)

    def dated(table):
        return {
            name: {k: v if k == "members" else {year: v} for k, v in entry.items()}
            for name, entry in table.items()
        }

    return Simulation(
        situation={
            "people": dated(people),
            "benunits": dated(units),
            "households": dated(flats),
        }
    ), list(units)


def has_component(home):
    everyone = [a for o in home["owners"] for a in o["children"]]
    for g in home["others"]:
        everyone += g["people"] + [g["child"]] * bool(g["child"])
    return any(a["component"] is not None for a in everyone)


def pays(home):
    return any(g["pays"] != "nobody" for g in home["others"])


@pytest.mark.parametrize("year", range(2015, 2027))
def test_drawn(year):
    r = random.Random(f"closing {year}")
    batches = {}
    for number in range(150):
        home = draw(r, year)
        if any(g["head"] for g in home["others"]):
            for g in home["others"]:
                g["lives_with"] = None
        home["number"] = number
        key = (home["route"] if pays(home) else "boarder", has_component(home))
        batches.setdefault(key, []).append(home)
    wrong, bearing, done = [], 0, 0
    for homes in batches.values():
        sim, units = simulation(homes, year)
        values = sim.calculate("housing_costs_minimum_guarantee_addition", year)
        values = dict(zip(units, values))
        for place, home in enumerate(homes):
            expected = rule(home)
            got = [
                float(values[f"h{place}_owner{n}_"]) / W * 100
                for n in range(len(home["owners"]))
            ]
            costs = [-(-o["costs"] // W) for o in home["owners"]]
            done += 1
            bearing += any(e < c for e, c in zip(expected, costs))
            near = 0.6 if len(costs) == 1 else 2.1  # shares are rounded one by one
            if any(abs(a - b) > near for a, b in zip(got, expected)):
                wrong.append(
                    f"#{home['number']} model {[round(x, 2) for x in got]} "
                    f"rule {expected} {home}"
                )
    # Always fails, to put the count in the log.
    raise AssertionError(
        f"DRAWN {year}: {done} homes, {bearing} with a deduction, {len(batches)} "
        f"simulations, {len(wrong)} differ. " + " || ".join(wrong[:3])
    )
