"""Made-up pensioner homes and the law's amounts, worked out without the model.

State Pension Credit Regulations 2002, Schedule II, paragraphs 1, 2 and 14.
"""

import random

# Schedule II paragraph 14(1) and (2) at 15 April of each year: the lowest amount,
# the income limits, and the amount from each limit up.
RATES = {
    2015: (14.55, (129, 189, 246, 328, 408), (33.40, 45.85, 75.05, 85.45, 93.80)),
    2016: (14.65, (133, 195, 253, 338, 420), (33.65, 46.20, 75.60, 86.10, 94.50)),
    2017: (14.80, (136, 200, 259, 346, 430), (34.00, 46.65, 76.35, 86.95, 95.45)),
    2018: (15.25, (139, 204, 265, 354, 439), (35.00, 48.05, 78.65, 89.55, 98.30)),
    2019: (15.60, (143, 209, 272, 363, 451), (35.85, 49.20, 80.55, 91.70, 100.65)),
    2020: (15.85, (149, 217, 283, 377, 469), (36.45, 50.05, 81.90, 93.25, 102.35)),
    2021: (15.95, (149, 217, 283, 377, 469), (36.65, 50.30, 82.30, 93.70, 102.85)),
    2022: (16.45, (154, 224, 292, 389, 484), (37.80, 51.85, 84.85, 96.60, 106.05)),
    2023: (18.10, (162, 236, 308, 410, 511), (41.60, 57.10, 93.40, 106.35, 116.75)),
    2024: (19.30, (176, 256, 334, 445, 554), (44.40, 60.95, 99.65, 113.50, 124.55)),
    2025: (19.65, (183, 266, 348, 463, 577), (45.15, 62.00, 101.35, 115.45, 126.65)),
    2026: (20.40, (192, 279, 365, 485, 605), (46.85, 64.35, 105.20, 119.85, 131.45)),
}
# Standard minimum guarantee and savings credit threshold: single, couple.
GUARANTEE = {
    2015: (151.20, 230.85), 2016: (155.60, 237.55), 2017: (159.35, 243.25),
    2018: (163.00, 248.80), 2019: (167.25, 255.25), 2020: (173.75, 265.20),
    2021: (177.10, 270.30), 2022: (182.60, 278.70), 2023: (201.05, 306.85),
    2024: (218.15, 332.95), 2025: (227.10, 346.60), 2026: (238.00, 363.25),
}  # fmt: skip
THRESHOLD = {
    2015: (126.50, 201.80), 2016: (133.82, 212.97), 2017: (137.35, 218.42),
    2018: (140.67, 223.82), 2019: (144.38, 229.67), 2020: (150.47, 239.17),
    2021: (153.70, 244.12), 2022: (158.47, 251.70), 2023: (174.49, 277.12),
    2024: (189.80, 301.22), 2025: (198.27, 314.34), 2026: (208.07, 329.75),
}  # fmt: skip
CHILD_BENEFIT = {
    2015: 20.70, 2016: 20.70, 2017: 20.70, 2018: 20.70, 2019: 20.70, 2020: 21.05,
    2021: 21.15, 2022: 21.80, 2023: 24.00, 2024: 25.60, 2025: 26.05, 2026: 27.05,
    2027: 27.05,
}  # fmt: skip
ALLOWANCE = {
    2015: 10600, 2016: 11000, 2017: 11500, 2018: 11850, 2019: 12500, 2020: 12500,
}  # fmt: skip
REGIONS = ["LONDON", "NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
# course: (current_education, full-time)
COURSES = {
    "none": ("NOT_IN_EDUCATION", False),
    "school": ("UPPER_SECONDARY", True),
    "college": ("POST_SECONDARY", True),
    "college part-time": ("POST_SECONDARY", False),
    "university": ("TERTIARY", True),
    "university part-time": ("TERTIARY", False),
}


def person(age, wage=0, hours=0, course="none", started=None, uc=0, leave=0):
    return dict(
        age=age,
        wage=round(wage, 2),
        hours=hours,
        course=course,
        started=started,
        uc=uc,
        leave=leave,
    )


# ---- the law ----
def qualifying_young_person(p):
    """SSCBA 1992 s.142 and Child Benefit Regs 2006 reg 3."""
    if p["age"] < 16:
        return True
    return p["course"] in ("school", "college") and (
        p["age"] < 19 or (p["age"] == 19 and p["started"] < 19)
    )


def full_time_student(p):
    """Income Support Regs 1987 reg 61(1)."""
    if qualifying_young_person(p):
        return False
    if p["age"] < 19:
        return p["course"] == "university"
    return p["course"] in ("school", "college", "university")


def exempt(p, student):
    # 14(1): 18 or over. 14(7)(c). 14(7)(h).
    return p["age"] < 18 or student(p) or (p["age"] < 25 and p["uc"] and not p["wage"])


def amount(p, income, rates):
    low, limits, amounts = rates
    value = low
    if p["hours"] >= 16 and not p["leave"]:
        for limit, step in zip(limits, amounts):
            if income >= limit:
                value = step
    return value


def income_of(p):
    return p["wage"] + p["uc"] + p["leave"]


def family_deductions(family, year, rates, student=full_time_student):
    """The weekly deductions that one family brings, one for each adult who brings
    one, with a couple counting once."""
    if family["kind"] in ("own", "lodger", "lodger and pupil"):
        return []
    people = family["people"]
    top = people[:2] if family["couple"] else people[:1]
    children = people[len(top) :]
    benefit = CHILD_BENEFIT[year] if family["child_benefit"] else 0
    joint = sum(map(income_of, top)) + benefit
    found = [max([0] + [amount(p, joint, rates) for p in top if not exempt(p, student)])]
    return found + [
        0 if exempt(p, student) else amount(p, income_of(p), rates) for p in children
    ]


def enrolled(p):
    """Housing Benefit: any full-time course."""
    return p["course"] in ("school", "college", "university")


def housing_benefit_deduction(home, year, rates):
    if home["attendance"]:
        return 0
    return sum(
        sum(family_deductions(f, year, rates, enrolled)) for f in home["families"]
    )


def law_deduction(home, year, rates):
    """(weekly deduction, whether it can be settled)"""
    if home["attendance"]:
        return 0, True
    total, housing_benefit = 0, 0
    for family in home["families"]:
        own = family_deductions(family, year, rates)
        if home["rent"]:
            # 14(7)(dd): none for someone Housing Benefit already has one for.
            theirs = family_deductions(family, year, rates, enrolled)
            housing_benefit += sum(theirs)
            own = [0 if h else o for o, h in zip(own, theirs)]
        total += sum(own)
    return total, not home["rent"] or housing_benefit < home["rent"] - 10


# ---- the draws ----
def wages(rng, hours):
    return hours * rng.uniform(8, 20)


def worker(rng, low, high, course="none"):
    hours = rng.randint(18, 45)
    return person(rng.randint(low, high), wages(rng, hours), hours, course)


def short_hours(rng, age, course="none", started=None):
    hours = rng.randint(4, 14)
    return person(age, wages(rng, hours), hours, course, started)


def pupil(rng, ages=(16, 17, 18, 18, 18, 19)):
    age, course = rng.choice(ages), rng.choice(["school", "college"])
    started = rng.randint(16, 17) if age > 16 else 16
    if rng.random() < 0.4:
        return short_hours(rng, age, course, started)
    return person(age, course=course, started=started)


def draw_family(rng):
    kinds = {
        "worker": 26, "few hours": 6, "no work": 8, "under 25 on UC": 5,
        "over 25 on UC": 5, "under 25 on UC with wages": 3, "couple": 10,
        "university": 8, "university with full job": 3, "part-time course": 5,
        "adult at college": 3, "own": 8, "parent and pupil": 7,
        "couple and pupil": 4, "apprentice": 5, "lodger": 4, "lodger and pupil": 2,
        "student and pupil couple": 1, "worker and pupil couple": 1,
        "pupil alone": 2, "aged 16 or 17": 2, "maternity": 1,
    }  # fmt: skip
    kind = rng.choices(list(kinds), kinds.values())[0]
    couple = child_benefit = False
    p = None
    if kind == "worker":
        p = [worker(rng, 18, 60)]
    elif kind == "few hours":
        p = [short_hours(rng, rng.randint(18, 60))]
    elif kind == "no work":
        p = [person(rng.randint(18, 60))]
    elif kind == "under 25 on UC":
        p = [person(rng.randint(19, 24), uc=rng.randint(50, 80))]
    elif kind == "over 25 on UC":
        p = [person(rng.randint(26, 60), uc=rng.randint(70, 100))]
    elif kind == "under 25 on UC with wages":
        p = [worker(rng, 19, 24)]
        p[0]["uc"] = rng.randint(5, 40)
    elif kind == "couple":
        a = worker(rng, 25, 58)
        age = max(20, min(60, a["age"] + rng.randint(-5, 5)))
        b = worker(rng, age, age) if rng.random() < 0.6 else person(age)
        p, couple = [a, b], True
    elif kind == "university":
        age = rng.randint(18, 30)
        p = [
            short_hours(rng, age, "university")
            if rng.random() < 0.5
            else person(age, course="university")
        ]
    elif kind == "university with full job":
        p = [worker(rng, 19, 40, "university")]
    elif kind == "part-time course":
        p = [
            worker(
                rng, 18, 50, rng.choice(["college part-time", "university part-time"])
            )
        ]
    elif kind == "adult at college":
        age = rng.randint(20, 50)
        p = [person(age, course="college", started=age)]
    elif kind == "own":
        p, child_benefit = [pupil(rng)], True
    elif kind in ("parent and pupil", "lodger and pupil"):
        p, child_benefit = [worker(rng, 38, 55), pupil(rng)], True
    elif kind == "couple and pupil":
        a = worker(rng, 40, 55)
        b = person(a["age"] + rng.randint(-3, 3))
        p, couple, child_benefit = [a, b, pupil(rng)], True, True
    elif kind == "apprentice":
        hours = rng.randint(30, 40)
        p = [person(rng.randint(17, 24), hours * rng.uniform(5, 11), hours)]
    elif kind == "lodger":
        p = [worker(rng, 22, 58)]
    elif kind == "student and pupil couple":
        p, couple = [person(rng.randint(19, 24), course="university")], True
        p.append(
            worker(rng, 18, 18, "school") if rng.random() < 0.5 else pupil(rng, (18,))
        )
        p[1]["started"] = 17
    elif kind == "worker and pupil couple":
        p, couple = [worker(rng, 19, 25), pupil(rng, (18,))], True
    elif kind == "pupil alone":
        p = [pupil(rng, (18, 18, 19))]
    elif kind == "aged 16 or 17":
        p = [short_hours(rng, rng.randint(16, 17))]
    elif kind == "maternity":
        p = [person(rng.randint(24, 40), 0, 35, leave=rng.randint(130, 180))]
    return dict(kind=kind, people=p, couple=couple, child_benefit=child_benefit)


def draw_home(rng, year):
    couple = rng.random() < 0.4
    # Everyone reached State Pension age well before April 2016, or well after.
    before = year <= 2018 or rng.random() < 0.5
    youngest = max(68, 66 + year - 2016) + 1
    ages = (youngest, youngest + 12) if before else (68, 61 + year - 2016)
    if ages[1] < ages[0]:
        before, ages = True, (youngest, youngest + 12)
    top = (ALLOWANCE.get(year, 12570) - 150) / 52
    guarantee = GUARANTEE[min(year, 2026)][couple]
    size = 2 if couple else 1
    pensions = [
        round(min(top, rng.uniform(0.6, 1.25) * guarantee / size), 2)
        for _ in range(size)
    ]
    rent = 0
    if rng.random() < 0.12:
        rent = rng.randint(120, 220)
        pensions = [round(rng.uniform(0.6, 0.93) * guarantee / size, 2)] * size
    wanted = rng.choices([1, 2, 3, 4], [50, 28, 14, 8])[0]
    families = []
    while wanted:
        family = draw_family(rng)
        if len(family["people"]) <= wanted:
            families.append(family)
            wanted -= len(family["people"])
    costs = rng.uniform(5, 60) if rng.random() < 0.65 else rng.uniform(60, 150)
    return dict(
        region=rng.choices(REGIONS, [20, 20, 20, 20, 20])[0],
        ages=[rng.randint(*ages) for _ in range(size)],
        pensions=pensions,
        before=before,
        attendance=rng.random() < 0.08,
        rent=rent,
        families=families,
        costs=round(costs, 2),
        council_tax=rng.randint(1200, 2200),
    )


def draw(year, count):
    rng = random.Random(3609 * 10_000 + year)
    return [draw_home(rng, year) for _ in range(count)]


# ---- how a home is entered in the model ----
def tables(homes, enter_costs, entries=True):
    people, units, households, first = {}, {}, {}, []
    for h, home in enumerate(homes):
        owner, members = [], []
        for i, (age, pension) in enumerate(zip(home["ages"], home["pensions"])):
            name = f"{h}p{i}"
            people[name] = {
                "age": age,
                "state_pension": pension * 52,
                "is_household_head": i == 0,
            }
            if entries:
                people[name].update(
                    current_education="NOT_IN_EDUCATION", is_in_full_time_education=False
                )
            if home["attendance"] and i == 0:
                people[name]["aa_category"] = "LOWER"
            owner.append(name)
        first.append(len(units))
        units[f"{h}u"] = {
            "members": owner,
            "claims_all_entitled_benefits": True,
            **home.get("unit_more", {}),
        }
        if enter_costs:
            units[f"{h}u"]["pension_credit_eligible_housing_costs"] = home["costs"] * 52
        for f, family in enumerate(home["families"]):
            names = []
            for i, p in enumerate(family["people"]):
                name = f"{h}f{f}q{i}"
                course, full_time = COURSES[p["course"]]
                people[name] = {
                    "age": p["age"],
                    "employment_income": p["wage"] * 52,
                    "weekly_hours": p["hours"],
                }
                if entries and not p.get("blank"):
                    people[name].update(
                        current_education=course, is_in_full_time_education=full_time
                    )
                    if p["started"]:
                        people[name][
                            "age_started_or_accepted_current_education_or_training"
                        ] = p["started"]
                if p["uc"]:
                    people[name]["universal_credit_reported"] = p["uc"] * 52
                if p["leave"]:
                    people[name]["statutory_maternity_pay"] = p["leave"] * 52
                if family["child_benefit"] and i < (2 if family["couple"] else 1):
                    people[name]["is_parent"] = family["kind"] != "own"
                if i == 0 and family["kind"].startswith("lodger"):
                    people[name].update(
                        pays_rent_to_householder=True,
                        rent_paid_as_lodger=90 * 52,
                        householder_relationship="NOT_CLOSE_RELATIVE",
                    )
                people[name].update(p.get("more", {}))
                names.append(name)
            if family["kind"] == "own":
                units[f"{h}u"]["members"].extend(names)
            else:
                units[f"{h}f{f}"] = {
                    "members": names,
                    "claims_all_entitled_benefits": False,
                    "would_claim_uc": any(p["uc"] for p in family["people"]),
                    "would_claim_child_benefit": family["child_benefit"],
                }
            members += names
        households[f"{h}h"] = {
            "members": owner[: len(home["ages"])] + members,
            "region": home["region"],
            "council_tax": home["council_tax"],
            "tenure_type": "RENT_FROM_HA" if home["rent"] else "OWNED_OUTRIGHT",
            **({"rent": home["rent"] * 52} if home["rent"] else {}),
            **home.get("more", {}),
        }
    return {"people": people, "benunits": units, "households": households}, first
