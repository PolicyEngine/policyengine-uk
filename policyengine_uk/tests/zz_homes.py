"""Made-up homes for one year, drawn at random. Throwaway: not for the pull request."""

import random

ENGLAND = ["LONDON", "NORTH_WEST", "SOUTH_EAST", "WEST_MIDLANDS"]
COUNCILS = ["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES", "WESTMINSTER"]


def draw(rng, i, year=2021, scotland=0.25):
    """One home: ({person: values}, {family: values}, household values)."""
    r = rng.random
    u = r()
    if u < scotland:
        region = "SCOTLAND"
    elif u < scotland + 0.15:
        region = "WALES"
    elif u < scotland + 0.27:
        region = "NORTHERN_IRELAND"
    else:
        region = rng.choice(ENGLAND)
    people, units = {}, {}
    pay = rng.choice([0, 1, 1, 1, 1, 1]) * rng.randrange(5_000, 60_001, 50)
    couple = r() < 0.5
    adult = {"age": rng.randrange(19, 64), "employment_income": pay}
    adult["weekly_hours"] = 37.5 if pay > 14_000 else (18 if pay else 0)
    family = {f"a{i}": adult}
    if r() < 0.12:
        adult["private_pension_income"] = rng.randrange(500, 9_000, 7)
    if r() < 0.06:
        adult["private_pension_income"] = rng.randrange(3_000, 5_400, 7)
    if r() < 0.06:
        adult["maternity_allowance"] = rng.randrange(1_000, 5_900, 9)
    if r() < 0.05:
        adult["esa_contrib"] = rng.randrange(1_000, 5_900, 9)
    if r() < 0.08:
        adult["savings_interest_income"] = rng.randrange(10, 900)
    if r() < 0.08:
        adult["employee_pension_contributions"] = round(pay * 0.05, 2)
    if r() < 0.1:
        adult["uc_limited_capability_for_WRA"] = True
    if couple:
        mixed = r() < 0.12
        second = r() < 0.4
        family[f"p{i}"] = {
            "age": rng.randrange(66, 80) if mixed else rng.randrange(19, 66),
            "employment_income": rng.randrange(2_000, 30_000, 50) if second else 0,
            "weekly_hours": 20 if second else 0,
        }
        if mixed:
            family[f"p{i}"]["state_pension_reported"] = rng.randrange(3_000, 9_400, 13)
            adult["age"] = max(adult["age"], 50)
    ages = []
    for j in range(rng.choice([0, 0, 1, 1, 2, 2, 3, 4])):
        age = rng.randrange(0, 18)
        ages.append(age)
        child = {"age": age}
        if age < 12 and r() < 0.35:
            child["childcare_expenses"] = rng.randrange(500, 14_000, 10)
        family[f"c{i}_{j}"] = child
        if r() < 0.05:
            child["dla_sc_category"] = "MIDDLE"
    unit = {"members": list(family), "would_claim_uc": r() < 0.9}
    people.update(family)
    units[f"b{i}"] = unit
    entered = r()
    if entered < 0.03:
        unit["universal_credit"] = rng.randrange(100, 6_000)
    elif entered < 0.05:
        unit["would_claim_uc"] = False
        adult["child_tax_credit_reported"] = 2_000
        adult["working_tax_credit_reported"] = 1_000
    elif entered < 0.07:
        unit["would_claim_uc"] = False
        adult["housing_benefit_reported"] = 3_000
    # A second family.
    other = r()
    if other < 0.12:
        earns = r() < 0.6
        people[f"g{i}"] = {
            "age": rng.randrange(19, 32),
            "employment_income": rng.randrange(3_000, 26_000, 50) if earns else 0,
            "weekly_hours": 30 if earns else 0,
        }
        units[f"g_unit{i}"] = {"members": [f"g{i}"], "would_claim_uc": r() < 0.8}
    elif other < 0.27:
        people[f"e{i}"] = {
            "age": rng.randrange(68, 92),
            "state_pension_reported": rng.randrange(5_000, 9_300, 13),
            "aa_category": rng.choice(["HIGHER", "LOWER", "NONE"]),
        }
        units[f"e_unit{i}"] = {"members": [f"e{i}"], "would_claim_uc": False}
        if r() < 0.25:
            adult["pip_dl_category"] = "STANDARD"
        if r() < 0.7:
            adult["uc_has_regular_and_substantial_caring_responsibilities"] = True
            if pay and r() < 0.7:
                adult["employment_income"] = rng.randrange(7_000, 14_000, 50)
    if r() < 0.04 and not couple:
        adult["employment_income"] = 0
        adult["weekly_hours"] = 0
        adult["private_pension_income"] = rng.randrange(3_600, 5_200, 7)
    if f"g{i}" in people and r() < 0.35:
        people[f"g{i}"].update(
            pip_dl_category="STANDARD",
            employment_income=rng.randrange(7_000, 14_000, 50),
            uc_has_regular_and_substantial_caring_responsibilities=True,
        )
        units[f"g_unit{i}"]["would_claim_uc"] = True
        if not couple and r() < 0.6:
            unit["would_claim_uc"] = False
            adult.update(employment_income=0, weekly_hours=0, pip_dl_category="STANDARD")
            if r() < 0.5:
                adult["income_support_reported"] = 3_000
            else:
                adult.update(age=rng.randrange(67, 90), state_pension_reported=6_000)
    tenure = rng.choice(
        ["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY"] * 2
        + ["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE"]
    )
    home = {
        "members": list(people),
        "region": region,
        "tenure_type": tenure,
        "council_tax": rng.randrange(700, 3_000, 10),
    }
    if tenure.startswith("RENT"):
        home["rent"] = rng.randrange(3_000, 18_000, 50)
        if r() < 0.08:
            unit["in_specified_or_temporary_accommodation"] = True
    if region == "LONDON" and r() < 0.6:
        home["local_authority"] = rng.choice(COUNCILS)
    if region == "SOUTH_EAST" and r() < 0.4:
        home["local_authority"] = "OXFORD"
    return people, units, home


def homes(count, seed, year=2021, scotland=0.25):
    rng = random.Random(seed)
    return [draw(rng, i, year, scotland) for i in range(count)]


def situation(drawn, year=2021, extra=None):
    """``extra`` gives more values for families: {name: {variable: value}}."""
    people, units, households = {}, {}, {}

    def dated(values):
        return {
            k: v if k == "members" else {year: v} for k, v in values.items()
        }

    for i, (a, b, c) in enumerate(drawn):
        people.update({k: dated(v) for k, v in a.items()})
        units.update({k: dated(v) for k, v in b.items()})
        households[f"h{i}"] = dated(c)
    for name, values in (extra or {}).items():
        units[name].update(dated(values))
    return {"people": people, "benunits": units, "households": households}


def odd_homes(count, seed, year=2021):
    """The same homes with more of what an award can touch."""
    rng = random.Random(1_000 + seed)
    r = rng.random
    out = homes(count, seed, year)
    for people, units, home in out:
        names = list(people)
        head = people[names[0]]
        unit = units[next(iter(units))]
        for name, person in people.items():
            if name.startswith("c"):
                if r() < 0.8:
                    person["months_since_last_birthday"] = rng.randrange(0, 12)
                if person["age"] > 4 and r() < 0.25:
                    person["age"] = rng.randrange(0, 5)
        if r() < 0.15:
            head["council_tax_benefit_reported"] = rng.randrange(100, 1_200, 10)
        if r() < 0.12:
            unit["in_specified_or_temporary_accommodation"] = True
        if r() < 0.06:
            head["self_employment_income"] = rng.randrange(-6_000, 20_000, 50)
        if r() < 0.05:
            head["widowed_parents_allowance"] = rng.randrange(1_000, 6_300, 10)
        if r() < 0.06:
            head["pip_dl_category"] = "STANDARD"
        if r() < 0.05 and head["employment_income"]:
            head["uc_has_regular_and_substantial_caring_responsibilities"] = True
        if r() < 0.05:
            head["student_loans"] = 3_000
        if r() < 0.1:
            home["council_tax"] = rng.randrange(2_000, 5_000, 10)
        if home["region"] == "SOUTH_EAST":
            home["local_authority"] = "OXFORD"
        if home["region"] == "LONDON":
            home["local_authority"] = rng.choice(COUNCILS)
        if r() < 0.3:
            low = rng.randrange(5_000, 34_000, 50)
            if head["employment_income"]:
                head["employment_income"] = low
                head["weekly_hours"] = 37.5 if low > 14_000 else 18
    return out
