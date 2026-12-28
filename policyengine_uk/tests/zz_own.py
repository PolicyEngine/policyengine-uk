"""Made-up homes for a check of the Carer Additional Person Payment.

Each home draws its facts one by one, week by week, and the payment is added up
by hand from SSI 2023/302 regs 14, 14B, 16 and 42. No survey data."""

import random

YEARS = [2026] * 11 + [2025] * 2 + [2024, 2023] + [2027] * 2 + [2028] * 2 + [2029, 2030, 2030, 2035]
LAW = {2026: (86.45, 10.40, 204)}


def window(r, longest=52):
    """A run of weeks that starts or ends the year, or lies inside it."""
    n = r.randint(1, longest)
    first = r.choice([0, 52 - n, r.randint(0, 52 - n)])
    return first, first + n


def carer(r, year, rate, limit, moved, in_scotland, enter):
    me, lap, facts = {}, [0.0] * 52, []
    award = [1] * 52 if in_scotland else [0] * 52
    old = r.random() < 0.35
    me["age"] = r.choice([67, 70]) if old else r.choice([18, 24, 31, 47, 62])
    me["care_hours"] = 40
    if moved:
        n = r.randint(1, 13)
        award = [1] * n + [0] * (52 - n)
        facts.append(f"mover{n}")
    elif enter == "award" and in_scotland:
        a, b = window(r)
        award = [int(a <= w < b) for w in range(52)]
        me["carer_support_payment_pre_overlap"] = round((b - a) * rate, 2)
        facts.append(f"award{a}-{b}")
    elif r.random() < 0.25:
        weekly = r.choice([60, limit, limit + 0.01, limit + 40])
        me["employment_income"] = round(weekly * 52, 2)
        facts.append(f"earn{weekly:g}")
        if weekly > limit:
            award = [0] * 52

    def add(name, weekly, a, b):
        for w in range(a, b):
            lap[w] += weekly
        me[name] = round(weekly * (b - a), 2)
        facts.append(f"{name.split('_')[0]}{weekly:g}x{a}-{b}")

    edge = [rate, round(rate - 0.01, 2), round(rate + 0.01, 2)]
    if old and r.random() < 0.8:
        a, b = (0, 52) if r.random() < 0.65 else (r.randint(1, 51), 52)
        add("state_pension", r.choice([5, 41.2, 86, 130.05, 241.3] + edge), a, b)
    if r.random() < 0.3:
        a, b = (0, 52) if r.random() < 0.4 else window(r)
        add("war_widows_pension", r.choice([12.5, 43.22, 75, 142.3] + edge), a, b)
        me["war_widows_pension_weeks"] = b - a
    if not old and r.random() < 0.3:
        name, weekly, longest = r.choice(
            [("esa_contrib", 95.55, 52), ("esa_contrib", 75.65, 52), ("jsa_contrib", 95.55, 26),
             ("jsa_contrib", 75.65, 26), ("maternity_allowance", 194.32, 39), ("maternity_allowance", 30, 39)]
        )
        a, b = window(r, longest)
        add(name, weekly, a, b)
    left = [max(round(rate - x, 2), 0) * k for x, k in zip(lap, award)]
    # Each additional person has weeks of their own.
    people = []
    for _ in range(r.choice([0, 1, 1, 1, 2, 2, 4])):
        people.append((0, 52) if r.random() < 0.8 else window(r))
    due = [sum(1 for w in range(a, b) if left[w] > 0) for a, b in people]
    me["carer_additional_people_count"] = len(people)
    weeks_known = r.random() < 0.4 and people and sum(due) % len(people) == 0
    if weeks_known:
        me["carer_additional_person_weeks"] = sum(due) // len(people)
    elif r.random() < 0.1:
        me["carer_additional_person_weeks"] = r.choice([-1, -7])
    if any(p != (0, 52) for p in people):
        facts.append(f"care{people}")
    if r.random() < 0.15:
        name = r.choice(["esa_contrib", "war_widows_pension", "state_pension", "maternity_allowance", "incapacity_benefit"])
        if name not in me:
            me[name] = r.choice([0, -0.01, -900])
            facts.append(f"{name}={me[name]}")
    if not people and r.random() < 0.5:
        me["carer_additional_people_count"] = r.choice([-1, -3])
    paid = round(sum(left), 2)
    return me, facts, sum(due), paid, bool(weeks_known)


def home(n, year, rate, limit):
    r = random.Random(f"check-3606-{n}")
    r.choice(YEARS)
    nation = r.choice(["SCOTLAND"] * 5 + ["ENGLAND", "WALES", "NORTHERN_IRELAND"])
    scotland = nation == "SCOTLAND"
    mover = not scotland and r.random() < 0.7
    enter = "paid" if mover else r.choice(["none", "none", "none", "paid", "award", "award-paid"])
    out = {"nation": nation, "families": [], "rent": r.choice([0, 0, 6500]), "council_tax": r.choice([900, 1800, 3000]),
           "town": {"ENGLAND": r.choice(["OXFORD", "OXFORD", "LEEDS"]), "SCOTLAND": r.choice(["GLASGOW_CITY", "HIGHLAND"]),
                    "WALES": "CARDIFF", "NORTHERN_IRELAND": "BELFAST"}[nation], "enter": enter}
    for f in range(r.choice([1, 1, 2])):
        family = {"carers": [], "partner": False, "children": 0, "uc": r.random() < 0.5}
        for c in range(r.choice([1, 1, 1, 2])):
            moved = mover and (f, c) == (0, 0)
            family["carers"].append(carer(r, year, rate, limit, moved, scotland, "award" if enter.startswith("award") else enter))
        family["partner"] = len(family["carers"]) == 1 and r.random() < 0.3
        family["children"] = r.choice([0, 0, 1, 2])
        out["families"].append(family)
    return out


def year_of(n):
    return random.Random(f"check-3606-{n}").choice(YEARS)
