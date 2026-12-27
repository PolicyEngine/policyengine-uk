"""Made-up homes for a throwaway comparison."""

import random

from policyengine_uk import Simulation

NATIONS = ["NORTH_EAST", "LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
RENTED = ["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY"]


def draw(r, kind):
    """One home: people, families, household inputs, and which are rents."""
    pay = lambda: r.choice([0, 0, 3_000, 9_000, 12_400, 20_000, 31_000, 60_000])
    age = lambda: r.choice([19, 24, 34, 35, 45, 58, 67, 71, 82])
    people = {"head": {"age": age(), "is_household_head": True, "employment_income": pay()}}
    first = ["head"]
    if r.random() < 0.4:
        people["partner"] = {"age": age(), "employment_income": pay()}
        first.append("partner")
    for c in range(r.choice([0, 0, 1, 2, 3])):
        people[f"kid{c}"] = {"age": r.randint(0, 17)}
        first.append(f"kid{c}")
    claims = lambda: {
        "would_claim_uc": r.random() < 0.7,
        "would_claim_housing_benefit": r.random() < 0.7,
        "would_claim_pc": r.random() < 0.7,
        "would_claim_council_tax_reduction": True,
    }
    families = [(first, claims())]
    rented = kind != "household" or r.random() < 0.8
    rent = r.randrange(200, 3_000) * 10 if rented else 0
    home = {
        "region": r.choice(NATIONS),
        "tenure_type": r.choice(RENTED) if rented else r.choice(["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE"]),
        "rent": rent,
        "council_tax": r.choice([0, 1_100, 1_640, 2_600]),
    }
    if home["region"] == "NORTHERN_IRELAND":
        home["council_tax"] = 0
    if home["tenure_type"] == "OWNED_WITH_MORTGAGE":
        home["mortgage_interest_repayment"] = 4_000
        home["mortgage_capital_repayment"] = 2_000
    if r.random() < 0.3:
        people["head"]["property_income"] = 1_500
    if r.random() < 0.15:
        people["head"]["sublet_income"] = 3_000
    n = 0
    liable = {"head": True}
    for role in r.sample(["sharer", "lodger", "boarder", "adult", "lodger"], r.choice([0, 1, 1, 2, 3])):
        n += 1
        who = f"{role}{n}"
        person = {"age": age(), "employment_income": pay()}
        names, inputs = [who], claims()
        if role == "sharer" and rented:
            liable[who] = True
            if kind == "household":
                inputs["liable_for_share_of_household_rent"] = True
        if role in ("lodger", "boarder"):
            person[f"rent_paid_as_{role}"] = r.randrange(50, 1_000) * 10
            person["householder_rent_agreement_type"] = r.choice(["UNKNOWN", "COMMERCIAL", "COMMERCIAL", "NON_COMMERCIAL"])
            person["householder_relationship"] = r.choice(["UNKNOWN", "NOT_CLOSE_RELATIVE", "CLOSE_RELATIVE"])
        people[who] = person
        if r.random() < 0.3:
            people[f"mate{n}"] = {"age": age(), "employment_income": pay()}
            names.append(f"mate{n}")
        if r.random() < 0.3:
            people[f"child{n}"] = {"age": r.randint(0, 15)}
            names.append(f"child{n}")
        families.append((names, inputs))
    if kind != "household":
        # Rents entered for each person or family, equal, unequal or in arrears.
        weights = {k: r.choice([1, 1, 2, 3]) for k in liable}
        left = rent
        for i, k in enumerate(liable):
            part = left if i == len(liable) - 1 else rent * weights[k] // sum(weights.values()) // 10 * 10
            left -= part
            people[k]["is_liable_for_household_rent"] = True
            people[k]["_owes"] = part
        for k, p in people.items():
            if k not in liable:
                p["is_liable_for_household_rent"] = False
                paid = p.get("rent_paid_as_lodger", 0) + p.get("rent_paid_as_boarder", 0)
                p["_owes"] = paid + (r.choice([0, 0, 1_000]) if paid else 0)
        for names, inputs in families:
            if kind == "family":
                inputs["benunit_rent"] = sum(people[k]["_owes"] for k in names)
        for p in people.values():
            owes = p.pop("_owes")
            if kind == "person":
                p["personal_rent"] = owes
    return people, families, home


RENTS = ("rent", "rent_paid_as_lodger", "rent_paid_as_boarder", "personal_rent", "benunit_rent")


def build(homes, year, times=1, reform=None):
    def dated(values):
        return {
            k: {year: round(v * times, 2) if k in RENTS else v}
            for k, v in values.items()
        }

    people, benunits, households = {}, {}, {}
    for h, (members, families, inputs) in enumerate(homes):
        for k, v in members.items():
            people[f"{k}_{h}"] = dated(v)
        for f, (names, v) in enumerate(families):
            benunits[f"f_{h}_{f}"] = {"members": [f"{k}_{h}" for k in names], **dated(v)}
        households[f"h_{h}"] = {"members": [f"{k}_{h}" for k in members], **dated(inputs)}
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )


def homes_for(seed, kind, n):
    r = random.Random(f"{seed}-{kind}")
    return [draw(r, kind) for _ in range(n)]
