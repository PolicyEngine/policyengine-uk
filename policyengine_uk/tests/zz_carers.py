"""Homes with somebody whom a person on Universal Credit cares for. Throwaway."""
import random

REGIONS = ["NORTH_WEST", "SOUTH_EAST", "LONDON", "WALES", "NORTHERN_IRELAND", "SCOTLAND", "SCOTLAND"]


def carer_homes(count, seed):
    rng = random.Random(9_000 + seed)
    r = rng.random
    out = []
    for i in range(count):
        people, units = {}, {}
        region = rng.choice(REGIONS)
        kind = rng.choice(["pension", "pension", "two", "couple", "works", "works", "esa", "esa", "support", "grandchild"])
        aid = rng.choice(["HIGHER", "LOWER"])
        old = {"age": rng.randrange(75, 93) if r() < .75 else rng.randrange(67, 75), "aa_category": aid,
               "state_pension_reported": rng.randrange(5_000, 9_400, 13),
               "private_pension_income": rng.randrange(0, 4_500, 7)}
        unit = {"would_claim_uc": False}
        family = {f"o{i}": old}
        if kind == "couple":
            family[f"q{i}"] = {"age": rng.randrange(67, 92), "aa_category": rng.choice([aid, "NONE"]), "state_pension_reported": rng.randrange(2_000, 9_300, 13)}
        if kind == "works":
            old = family[f"o{i}"] = {"age": rng.randrange(67, 80), "pip_dl_category": "STANDARD", "employment_income": rng.randrange(4_500, 13_000, 50),
                   "weekly_hours": rng.choice([16, 20, 30]), "working_tax_credit_reported": 3_000}
            if r() < .4:
                old["state_pension_reported"] = rng.randrange(500, 5_000, 13)
        if kind == "esa":
            family = {f"o{i}": {"age": rng.randrange(40, 65), "pip_dl_category": rng.choice(["STANDARD", "ENHANCED"]), "esa_income_reported": rng.randrange(4_000, 17_000, 11)},
                      f"q{i}": {"age": rng.randrange(67, 85), "aa_category": aid, "state_pension_reported": rng.randrange(3_000, 9_300, 13)}}
        if kind == "support":
            family = {f"o{i}": {"age": rng.randrange(20, 50), "pip_dl_category": "STANDARD", "income_support_reported": 2_000,
                      "private_pension_income": rng.randrange(2_500, 7_500, 7)}}
        if kind in ("support", "grandchild") or (kind == "esa" and r() < .3):
            for j in range(rng.choice([1, 1, 2])):
                family[f"k{i}_{j}"] = {"age": rng.choice([0, 1, 2, 2, 3, 3, 4, 8, 12]), "months_since_last_birthday": rng.randrange(0, 12)}
            if r() < .6:
                next(iter(family.values()))["child_tax_credit_reported"] = 2_500
        people.update(family)
        units[f"o_unit{i}"] = {"members": list(family), **unit}
        if kind == "two" or r() < .15:
            people[f"s{i}"] = {"age": rng.randrange(67, 90), "aa_category": aid, "state_pension_reported": rng.randrange(6_000, 9_300, 13), "private_pension_income": rng.randrange(0, 9_000, 13)}
            units[f"s_unit{i}"] = {"members": [f"s{i}"], "would_claim_uc": False}
        own = {"age": rng.randrange(26, 63), "pip_dl_category": "STANDARD", "uc_has_regular_and_substantial_caring_responsibilities": True,
               "employment_income": rng.choice([rng.randrange(9_250, 10_300, 50), rng.randrange(10_300, 11_000, 50), rng.randrange(7_000, 14_000, 50)]), "weekly_hours": 20}
        mine = {f"a{i}": own}
        if r() < .3:
            for j in range(rng.choice([1, 2])):
                mine[f"c{i}_{j}"] = {"age": rng.randrange(0, 16), "months_since_last_birthday": rng.randrange(0, 12)}
            own["employment_income"] = rng.randrange(17_000, 34_000, 50)
            own["weekly_hours"] = 37.5
        people.update(mine)
        units[f"a_unit{i}"] = {"members": list(mine), "would_claim_uc": True}
        tenure = rng.choice(["OWNED_OUTRIGHT", "OWNED_OUTRIGHT", "RENT_FROM_COUNCIL", "RENT_PRIVATELY"])
        home = {"members": list(people), "region": region, "tenure_type": tenure, "council_tax": rng.randrange(700, 3_000, 10)}
        if tenure.startswith("RENT"):
            home["rent"] = rng.randrange(3_000, 12_000, 50)
        if region == "SOUTH_EAST" and r() < .5:
            home["local_authority"] = "OXFORD"
        if region == "LONDON" and r() < .5:
            home["local_authority"] = rng.choice(["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES", "WESTMINSTER"])
        out.append((people, units, home))
    return out
