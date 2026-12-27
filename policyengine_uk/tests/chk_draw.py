"""Made-up homes for a check of one change. Throwaway: not for the pull request."""
import random

Y = 2021
REG = ["LONDON", "NORTH_WEST", "SOUTH_EAST", "NORTH_EAST", "SOUTH_WEST", "WALES", "WALES", "NORTHERN_IRELAND", "NORTHERN_IRELAND"]
LAS = {"LONDON": ["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES", "WESTMINSTER", None, None], "SOUTH_EAST": ["OXFORD", None, None, None]}


def draw(rng, i):
    r = rng.random
    region = "SCOTLAND" if r() < 0.3 else rng.choice(REG)
    people, units = {}, {}
    pay = 0 if r() < 0.1 else rng.randrange(5_000, 60_001, rng.choice([1, 10, 50]))
    kind = rng.choices(["couple", "lone", "single", "mixed"], [45, 30, 13, 12])[0]
    a = {"age": rng.randrange(18, 65), "employment_income": pay, "weekly_hours": 37.5 if pay > 15_000 else 17 if pay else 0}
    fam = {f"a{i}": a}
    if r() < 0.12:
        a["self_employment_income"] = rng.randrange(-9_000, 25_000, 50)
    if r() < 0.15:
        a["employee_pension_contributions"] = round(pay * rng.choice([0.03, 0.05, 0.12]), 2)
    if r() < 0.1:
        a["private_pension_income"] = rng.randrange(300, 12_000, 7)
    if r() < 0.07:
        a["uc_limited_capability_for_WRA"] = True
    if r() < 0.06:
        a["pip_dl_category"] = rng.choice(["STANDARD", "ENHANCED"])
    if r() < 0.05:
        a["uc_has_regular_and_substantial_caring_responsibilities"] = True
    if r() < 0.05:
        a["maternity_allowance"] = rng.randrange(1_000, 5_900, 9)
    if r() < 0.05:
        a["esa_contrib"] = rng.randrange(1_000, 5_900, 9)
    if r() < 0.05:
        a["savings_interest_income"] = rng.randrange(5, 2_000)
    if r() < 0.04:
        a["property_income"] = rng.randrange(200, 9_000, 50)
    if r() < 0.04:
        a["widowed_parents_allowance"] = rng.randrange(1_000, 6_300, 10)
    if r() < 0.04:
        a["student_loans"] = rng.randrange(2_000, 9_000, 100)
    if kind in ("couple", "mixed"):
        p = {"age": rng.randrange(18, 66), "employment_income": 0, "weekly_hours": 0}
        if r() < 0.5:
            p.update(employment_income=rng.randrange(3_000, 35_000, 10), weekly_hours=rng.choice([16, 20, 37.5]))
        if kind == "mixed":
            a["age"] = rng.randrange(45, 65)
            p.update(age=rng.randrange(67, 86), state_pension_reported=rng.randrange(1_500, 9_300, 13))
            if r() < 0.6:
                p.update(employment_income=0, weekly_hours=0)
            if r() < 0.3:
                p["aa_category"] = rng.choice(["LOWER", "HIGHER"])
            if r() < 0.35:
                a["council_tax_benefit_reported"] = rng.randrange(50, 1_500, 10)
        fam[f"p{i}"] = p
    kids = 0 if kind == "single" else rng.choice([0, 1, 1, 2, 2, 3, 4, 5] if kind != "mixed" else [0, 0, 0, 1])
    for j in range(kids):
        c = {"age": rng.randrange(0, 5) if r() < 0.45 else rng.randrange(0, 18), "months_since_last_birthday": rng.randrange(0, 12)}
        if c["age"] < 13 and r() < 0.4:
            c["childcare_expenses"] = rng.randrange(300, 16_000, 10)
        if r() < 0.06:
            c["dla_sc_category"] = rng.choice(["MIDDLE", "HIGHER"])
        fam[f"c{i}_{j}"] = c
    people.update(fam)
    unit = units[f"b{i}"] = {"members": list(fam), "would_claim_uc": r() < 0.93}
    x = r()
    if x < 0.05:
        unit["would_claim_uc"] = False
        a["child_tax_credit_reported"] = 2_500
        a["working_tax_credit_reported"] = 1_500
    elif x < 0.08:
        unit["would_claim_uc"] = False
        a["housing_benefit_reported"] = 3_500
    elif x < 0.11 and region == "SCOTLAND":
        a["best_start_pregnancy_weeks"] = 30
        a["best_start_foods_pregnancy_paid_weeks"] = rng.randrange(1, 30)
    x = r()
    if x < 0.12:  # a grown child
        e = r() < 0.7
        g = {"age": rng.randrange(18, 34), "employment_income": rng.randrange(2_000, 30_000, 50) if e else 0, "weekly_hours": 30 if e else 0}
        people[f"g{i}"] = g
        units[f"g_u{i}"] = {"members": [f"g{i}"], "would_claim_uc": r() < 0.8}
        if r() < 0.3:
            g["esa_contrib"] = rng.randrange(1_000, 5_900, 9)
    elif x < 0.2:  # another family with a child
        people[f"s{i}"] = {"age": rng.randrange(19, 50), "employment_income": rng.randrange(5_000, 40_000, 50), "weekly_hours": 30}
        people[f"k{i}"] = {"age": rng.randrange(0, 12), "months_since_last_birthday": rng.randrange(0, 12)}
        units[f"s_u{i}"] = {"members": [f"s{i}", f"k{i}"], "would_claim_uc": True}
    elif x < 0.38:  # an elderly parent, sometimes cared for
        o = {"age": rng.randrange(67, 93), "state_pension_reported": rng.randrange(3_000, 9_400, 13), "aa_category": rng.choice(["HIGHER", "LOWER", "NONE"])}
        if r() < 0.4:
            o["private_pension_income"] = rng.randrange(0, 6_000, 7)
        people[f"o{i}"] = o
        units[f"o_u{i}"] = {"members": [f"o{i}"], "would_claim_uc": False}
        if r() < 0.7:
            a["uc_has_regular_and_substantial_caring_responsibilities"] = True
            a["pip_dl_category"] = "STANDARD"
            a["employment_income"] = rng.randrange(7_000, 36_000 if kids else 14_000, 50)
    elif x < 0.42:  # a disabled person on an older benefit, with a carer
        d = {"age": rng.randrange(25, 60), "pip_dl_category": "STANDARD", rng.choice(["income_support_reported", "esa_income_reported"]): 3_000}
        if r() < 0.5:
            d["private_pension_income"] = rng.randrange(0, 5_000, 7)
        people[f"d{i}"] = d
        units[f"d_u{i}"] = {"members": [f"d{i}"], "would_claim_uc": False}
        a["uc_has_regular_and_substantial_caring_responsibilities"] = True
        a["pip_dl_category"] = "STANDARD"
        a["employment_income"] = rng.randrange(7_000, 14_000, 50)
        if r() < 0.4:
            people[f"m{i}"] = {"age": rng.randrange(0, 6), "months_since_last_birthday": rng.randrange(0, 12)}
            units[f"d_u{i}"]["members"].append(f"m{i}")
    tenure = rng.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY", "RENT_PRIVATELY", "OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE"])
    home = {"members": list(people), "region": region, "tenure_type": tenure, "council_tax": rng.randrange(600, 4_500, 10)}
    if tenure.startswith("RENT"):
        home["rent"] = rng.randrange(3_000, 24_000, rng.choice([1, 10, 50]))
        if r() < 0.1:
            unit["in_specified_or_temporary_accommodation"] = True
    if r() < 0.05:
        home["savings"] = rng.randrange(0, 15_900, 100)
    la = rng.choice(LAS.get(region, [None]))
    if la:
        home["local_authority"] = la
    return people, units, home


def homes(count, seed):
    rng = random.Random(77_000 + seed)
    return [draw(rng, i) for i in range(count)]


def situation(drawn, year=Y, extra=None):
    def dated(v):
        return {k: x if k == "members" else {year: x} for k, x in v.items()}
    out = {"people": {}, "benunits": {}, "households": {}}
    for i, (p, b, h) in enumerate(drawn):
        out["people"].update({k: dated(v) for k, v in p.items()})
        out["benunits"].update({k: dated(v) for k, v in b.items()})
        out["households"][f"h{i}"] = dated(h)
    for n, v in (extra or {}).items():
        out["benunits"][n].update(dated(v))
    return out
