"""Made-up pensioner homes. Nothing here comes from a survey."""

import random

YEARS = (2015, 2017, 2018, 2019, 2021, 2023, 2025, 2026)
COUNT = 160
REGIONS = ("LONDON", "NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND")
LIMITS = {
    2015: (129, 189, 246, 328, 408),
    2017: (136, 200, 259, 346, 430),
    2018: (139, 204, 265, 354, 439),
    2019: (143, 209, 272, 363, 451),
    2021: (149, 217, 283, 377, 469),
    2023: (162, 236, 308, 410, 511),
    2025: (183, 266, 348, 463, 577),
    2026: (192, 279, 365, 485, 605),
}
GUARANTEE = {
    2015: (151.20, 230.85),
    2017: (159.35, 243.25),
    2018: (163.00, 248.80),
    2019: (167.25, 255.25),
    2021: (177.10, 270.30),
    2023: (201.05, 306.85),
    2025: (227.10, 346.60),
    2026: (238.00, 363.25),
}
# what the person does: level, full-time, extra entries
DOES = {
    "nothing": ("NOT_IN_EDUCATION", False, {}),
    "school": ("UPPER_SECONDARY", True, {}),
    "college": ("POST_SECONDARY", True, {}),
    "university": ("TERTIARY", True, {}),
    "HNC": ("POST_SECONDARY", True, {"in_HE": True}),
    "part-time college": ("POST_SECONDARY", False, {}),
    "part-time university": ("TERTIARY", False, {}),
    "apprentice": ("NOT_IN_EDUCATION", False, {"is_apprentice": True}),
    "apprentice, day release": ("POST_SECONDARY", False, {"is_apprentice": True}),
    "apprentice at college": ("POST_SECONDARY", True, {"is_apprentice": True}),
    "trainee": ("NOT_IN_EDUCATION", True, {"is_in_approved_training": True}),
}


def someone(rng, year, age, does="nothing", work=None, started=None, uc=0):
    """work: None (draw), 0, "few" (under 16 hours) or "job"."""
    if work is None:
        work = rng.choices((0, "few", "job"), (40, 15, 45))[0]
    pence, hours = 0, 0
    if work == "few":
        hours, pence = rng.choice((6, 10, 15, 15.5)), rng.randint(3000, 14000)
        if rng.random() < 0.2:
            pence = 40000
    elif work == "job":
        hours = rng.choice((16, 16, 20, 30, 37))
        if rng.random() < 0.5:
            pence = rng.choice(LIMITS[year]) * 100 + rng.choice((-1, 0, 1, -300, 300))
            pence -= uc * 100
        else:
            pence = rng.randint(9000, 70000)
    return dict(
        age=age, does=does, pence=pence, hours=hours, started=started, uc=uc, more={}
    )


def young_pupil(rng, year, age=None, work=None, uc=0):
    age = age or rng.choice((18, 18, 19))
    return someone(
        rng,
        year,
        age,
        rng.choice(("school", "college")),
        work,
        rng.choice((16, 17)),
        uc,
    )


KINDS = {
    "pupil alone": 10,
    "student and pupil": 9,
    "two pupils": 4,
    "worker and pupil": 6,
    "student alone": 9,
    "two students": 3,
    "student and worker": 3,
    "college from 19": 4,
    "HNC at 18 or 19": 3,
    "part-time student": 4,
    "apprentice": 6,
    "apprentice, day release": 3,
    "apprentice of 18 at college": 2,
    "trainee of 18": 2,
    "parent and pupil": 6,
    "parents and pupil": 4,
    "parent and student": 4,
    "grandchild at school": 7,
    "grandchild at university": 3,
    "grandchild of 20 or more": 3,
    "grandchild at school, apart": 4,
    "lodger": 2,
    "lodger and pupil": 3,
    "lodger and pupil apart, entered": 2,
    "lodger and pupil apart, not entered": 2,
    "pupil on UC": 3,
    "pupil on UC with wages": 5,
    "worker of 16 to 24": 5,
    "aged 16 or 17": 3,
}


def family(rng, year):
    kind = rng.choices(list(KINDS), list(KINDS.values()))[0]
    f = dict(kind=kind, couple=False, benefit=False, where="own unit", people=[])
    put = f["people"].append

    def new(*a, **k):
        put(someone(rng, year, *a, **k))

    if kind == "pupil alone":
        put(young_pupil(rng, year))
    elif kind == "student and pupil":
        f["couple"] = True
        new(rng.randint(18, 25), "university")
        put(young_pupil(rng, year))
    elif kind == "two pupils":
        f["couple"] = True
        put(young_pupil(rng, year))
        put(young_pupil(rng, year))
    elif kind == "worker and pupil":
        f["couple"] = True
        new(rng.randint(18, 24), "nothing", rng.choice(("job", "job", 0)))
        put(young_pupil(rng, year))
    elif kind == "student alone":
        new(rng.randint(18, 24), "university", started=18)
    elif kind == "two students":
        f["couple"] = True
        new(rng.randint(18, 24), "university")
        new(rng.randint(18, 24), "university")
    elif kind == "student and worker":
        f["couple"] = True
        new(rng.randint(18, 24), "university")
        new(rng.randint(18, 24), "nothing", "job")
    elif kind == "college from 19":
        if rng.random() < 0.5:
            new(19, "college", started=19)
        else:
            new(rng.randint(20, 24), "college", started=rng.choice((17, 18, 20)))
    elif kind == "HNC at 18 or 19":
        new(rng.choice((18, 19)), "HNC", started=18)
    elif kind == "part-time student":
        new(
            rng.randint(18, 24),
            rng.choice(("part-time college", "part-time university")),
            started=17,
        )
    elif kind in ("apprentice", "apprentice, day release"):
        new(rng.randint(16, 24), kind, "job", started=17)
    elif kind == "apprentice of 18 at college":
        new(18, "apprentice at college", "job", started=17)
    elif kind == "trainee of 18":
        new(18, "trainee", 0, started=17)
    elif kind in ("parent and pupil", "parent and student"):
        new(rng.randint(38, 55))
        if kind == "parent and pupil":
            f["benefit"] = rng.random() < 0.5
            put(young_pupil(rng, year, rng.choice((16, 18, 18, 19))))
        else:
            new(rng.randint(18, 24), "university")
    elif kind == "parents and pupil":
        f["couple"], f["benefit"] = True, rng.random() < 0.5
        new(rng.randint(40, 55), work="job")
        new(rng.randint(40, 55))
        put(young_pupil(rng, year, rng.choice((17, 18, 19))))
    elif kind == "grandchild at school":
        f["where"], f["benefit"] = "pensioner's unit", True
        put(young_pupil(rng, year, rng.choice((16, 17, 18, 18, 18, 19, 19))))
    elif kind == "grandchild at university":
        f["where"] = "pensioner's unit"
        new(rng.randint(18, 22), "university")
    elif kind == "grandchild of 20 or more":
        f["where"] = "pensioner's unit"
        new(rng.randint(20, 24), "nothing", rng.choice(("job", "few")))
    elif kind == "grandchild at school, apart":
        f["responsible"] = True
        put(young_pupil(rng, year, rng.choice((18, 18, 19))))
    elif kind.startswith("lodger"):
        new(rng.randint(30, 55), work="job")
        f["people"][0]["lodger"] = True
        if kind != "lodger":
            put(young_pupil(rng, year))
        if "apart" in kind:
            f["split"] = True
            if kind.endswith(", entered"):
                f["people"][1]["more"] = {
                    "pension_credit_non_dependant_exception": "LODGER_HOUSEHOLD"
                }
    elif kind == "pupil on UC":
        put(young_pupil(rng, year, work=0, uc=rng.randint(40, 80)))
    elif kind == "pupil on UC with wages":
        put(
            young_pupil(
                rng, year, work=rng.choice(("job", "few")), uc=rng.randint(5, 60)
            )
        )
    elif kind == "worker of 16 to 24":
        new(rng.randint(16, 24), "nothing", rng.choice(("job", "job", 0)))
    elif kind == "aged 16 or 17":
        put(young_pupil(rng, year, rng.choice((16, 17))))
    return f


def home(rng, year):
    couple = rng.random() < 0.35
    # Reached State Pension age long before 6 April 2016, or clearly after it.
    before = year < 2021 or rng.random() < 0.6
    ages = (year - 1945, year - 1932) if before else (67, year - 1954)
    size = 2 if couple else 1
    rented = rng.random() < 0.3
    top = 0.93 if rented else 1.2
    pence = [
        round(100 * rng.uniform(0.6, top) * GUARANTEE[year][couple] / size)
        for _ in range(size)
    ]
    families = [family(rng, year)]
    while rng.random() < 0.3 and len(families) < 3:
        extra = family(rng, year)
        if extra["where"] == families[0]["where"] == "pensioner's unit":
            continue
        families.append(extra)
    draw = rng.random()
    if draw < 0.04:
        costs = 52  # 1p a week, in pence a year
    elif draw < 0.08:
        costs = 400 * 5200
    elif draw < 0.12:
        costs = rng.randint(100, 20000) * 100  # whole pounds a year
    else:
        costs = round(100 * 10 ** rng.uniform(0, 2.602)) * 52
    return dict(
        region=REGIONS[rng.randrange(5)],
        ages=[rng.randint(*ages) for _ in range(size)],
        pence=pence,
        before=before,
        blind=rng.random() < 0.06,
        rent=rng.randint(420, 480) if rented else 0,
        families=families,
        costs=costs,
        council_tax=rng.randint(1200, 2200),
    )


def draw(year):
    rng = random.Random(77_000_000 + year)
    return [home(rng, year) for _ in range(COUNT)]


def tables(homes, year, with_costs, new_inputs=True):
    people, units, households, first = {}, {}, {}, []
    for h, one in enumerate(homes):
        first.append(len(units))
        own = []
        for i, (age, pence) in enumerate(zip(one["ages"], one["pence"])):
            name = f"{h}_pensioner{i}"
            own.append(name)
            people[name] = dict(
                age=age,
                state_pension=pence * 52 / 100,
                is_household_head=i == 0,
                current_education="NOT_IN_EDUCATION",
                is_in_full_time_education=False,
                is_blind=one["blind"] and i == 0,
            )
        unit = units[f"{h}_pensioners"] = dict(
            members=own, claims_all_entitled_benefits=True
        )
        if with_costs:
            unit["pension_credit_eligible_housing_costs"] = one["costs"] / 100
        everyone = list(own)
        for f, fam in enumerate(one["families"]):
            names = []
            for i, p in enumerate(fam["people"]):
                name = f"{h}_f{f}_{i}"
                level, full_time, more = DOES[p["does"]]
                record = people[name] = dict(
                    age=p["age"],
                    employment_income=p["pence"] * 52 / 100,
                    weekly_hours=p["hours"],
                    current_education=level,
                    is_in_full_time_education=full_time,
                    **more,
                )
                if p["started"]:
                    record["age_started_or_accepted_current_education_or_training"] = p[
                        "started"
                    ]
                if p["uc"]:
                    record["universal_credit_reported"] = p["uc"] * 52
                if fam["kind"].startswith("parent") or "lodger and" in fam["kind"]:
                    record["is_parent"] = p["age"] >= 30
                if p.get("lodger"):
                    record.update(
                        pays_rent_to_householder=True,
                        rent_paid_as_lodger=90 * 52,
                        householder_relationship="NOT_CLOSE_RELATIVE",
                    )
                if new_inputs:
                    record.update(p["more"])
                names.append(name)
            everyone += names
            if fam["where"] == "pensioner's unit":
                own.extend(names)
                continue
            groups = [names[:1], names[1:]] if fam.get("split") else [names]
            for g, group in enumerate(groups):
                units[f"{h}_f{f}_unit{g}"] = dict(
                    members=group,
                    claims_all_entitled_benefits=False,
                    would_claim_uc=any(p["uc"] for p in fam["people"]),
                    would_claim_child_benefit=fam["benefit"],
                )
        households[f"{h}_home"] = dict(
            members=everyone,
            region=one["region"],
            council_tax=one["council_tax"],
            tenure_type="RENT_FROM_HA" if one["rent"] else "OWNED_OUTRIGHT",
            **({"rent": one["rent"] * 52} if one["rent"] else {}),
        )
    result = {"people": people, "benunits": units, "households": households}
    return {
        entity: {
            name: {k: v if k == "members" else {year: v} for k, v in record.items()}
            for name, record in table.items()
        }
        for entity, table in result.items()
    }, first
