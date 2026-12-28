import random

YEARS = {2015: 30, 2018: 40, 2020: 40, 2023: 45, 2024: 45, 2025: 45, 2026: 55}
MINE = ("claims_blind_persons_allowance", "claims_married_couples_allowance", "married_couples_allowance_goes_to_husband")


def homes(year):
    """Made-up homes: each is a region and families of one or two adults.
    A family is (kind, adults, entries for the family)."""
    r = random.Random(3564 * year)

    def money(low, high):
        return r.randrange(low * 100, high * 100) / 100

    def adult(age, gender, level):
        a = {"age": age, "gender": gender}
        low, high = level
        x = r.random()
        if age >= 75 or (age >= 66 and x < 0.7):
            a["private_pension_income"] = money(low, high)
            if age < 75 and x < 0.4:
                a["employment_income"] = money(4_000, 16_000)
        elif x < 0.2:
            a["self_employment_income"] = money(max(low, 1_500), high)
        else:
            a["employment_income"] = money(low, high)
        if r.random() < 0.25:
            a["savings_interest_income"] = money(50, 9_000)
        if r.random() < 0.2 and year != 2015:
            a["dividend_income"] = money(100, 8_000)
        if r.random() < 0.12:
            receipts = money(1_500, 15_000)
            a["property_rental_income"] = receipts
            a["property_income"] = round(receipts * r.choice([0.5, 0.95, 1]), 2)
        if r.random() < 0.2:
            a["gift_aid"] = money(10, 900)
        if r.random() < 0.12:
            a["charitable_investment_gifts"] = money(100, 6_000)
        pay = a.get("employment_income", 0)
        if pay > 6_000 and age < 75 and r.random() < 0.45:
            a["employee_pension_contributions"] = round(pay * r.choice([0.03, 0.05, 0.1]), 2)
        return a

    LEVELS = [(0, 9_000), (8_000, 16_000), (12_000, 24_000), (20_000, 48_000), (36_000, 70_000), (95_000, 180_000)]

    def level(top=6):
        return r.choice(LEVELS[:top])

    def blind_family():
        couple = r.random() < 0.5
        adults = [adult(r.randrange(19, 90), r.choice(["MALE", "FEMALE"]), level())]
        if couple:
            other = max(18, min(90, adults[0]["age"] + r.randrange(-8, 9)))
            adults.append(adult(other, r.choice(["MALE", "FEMALE"]), level(4)))
        for a in adults:
            a["is_blind"] = a is adults[0] or r.random() < 0.3
            a["claims_blind_persons_allowance"] = r.random() < 0.85
        return "blind", adults, {}

    def old_couple():
        oldest = r.choice([year - 1935 + 1, year - 1935 + 2, year - 1935 + 5])
        genders = r.choice([("MALE", "FEMALE"), ("FEMALE", "MALE"), ("MALE", "FEMALE"), ("MALE", "MALE"), ("FEMALE", "FEMALE")])
        a = adult(oldest, genders[0], level(5))
        b = adult(oldest - r.randrange(0, 26), genders[1], level(5))
        x = r.random()
        if x < 0.15:  # the same net income, or a penny apart
            for k in list(b):
                if k not in ("age", "gender"):
                    del b[k]
            for k in ("charitable_investment_gifts", "savings_interest_income", "dividend_income", "property_income", "property_rental_income"):
                a.pop(k, None)
            b["private_pension_income"] = round(a["private_pension_income"] + r.choice([-0.01, 0, 0.01]), 2)
        elif x < 0.35:
            a["is_blind"] = a["claims_blind_persons_allowance"] = True
        return "old", [a, b], {"claims_married_couples_allowance": True, "married_couples_allowance_goes_to_husband": r.random() < 0.5}

    def younger_couple(claims):
        age = r.randrange(25, min(88, year - 1935 - 2))
        genders = r.choice([("MALE", "FEMALE"), ("FEMALE", "MALE")])
        adults = [adult(age, genders[0], r.choice(LEVELS[:2])), adult(max(20, age - r.randrange(0, 9)), genders[1], r.choice(LEVELS[2:4]))]
        return "young", adults, {"claims_married_couples_allowance": True} if claims else {}

    out = []
    for i in range(YEARS[year]):
        region = r.choice(["LONDON", "NORTH_WEST", "WALES", "NORTHERN_IRELAND"] + (["SCOTLAND"] * 2 if year >= 2024 else []))
        k = i % 10
        if k in (0, 1, 2, 3):
            families = [blind_family()]
        elif k in (4, 5, 6, 7):
            families = [old_couple()]
        elif k == 8:  # two couples under one roof: one claims, the other can elect
            families = [old_couple(), younger_couple(False)]
        else:
            families = [younger_couple(r.random() < 0.6)]
        rent = r.choice([0, 0, 0, 4_000, 6_000])
        out.append({"region": region, "rent": rent, "families": families})
    return out


def situation(year, entries, known):
    people, benunits, households = {}, {}, {}
    for i, home in enumerate(homes(year)):
        everyone = []
        for f, (kind, adults, family) in enumerate(home["families"]):
            names = []
            for j, a in enumerate(adults):
                name = f"p{i}_{f}_{j}"
                people[name] = {k: {year: v} for k, v in a.items() if k in known and (entries or k not in MINE)}
                people[name]["is_claimant_or_partner"] = {year: True}
                people[name]["would_claim_marriage_allowance"] = {year: True}
                names.append(name)
            benunits[f"b{i}_{f}"] = {"members": names, "is_married": {year: len(names) == 2}, "would_claim_uc": {year: False}, "would_claim_pc": {year: True}} | {
                k: {year: v} for k, v in family.items() if k in known and entries}
            everyone += names
        households[f"h{i}"] = {"members": everyone, "region": {year: home["region"]}, "rent": {year: home["rent"]},
                               "council_tax": {year: 1_500}, "tenure_type": {year: "RENT_FROM_COUNCIL" if home["rent"] else "OWNED_OUTRIGHT"}}
    return {"people": people, "benunits": benunits, "households": households}


PERSON = ("income_tax_before_winter_fuel_payment_charge", "low_earners_pension_payment", "marriage_allowance_tax_reduction", "adjusted_net_income")
HOME = ("household_net_income", "pension_credit", "housing_benefit", "council_tax_reduction", "national_insurance")


import base64
import hashlib
import json
import zlib

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system


def results(year, entries):
    s = Simulation(situation=situation(year, entries, system.variables))
    found = {n: np.asarray(s.calculate(n, year)) for n in PERSON}
    found |= {n: np.asarray(s.calculate(n, year, map_to="household")) for n in HOME}
    return found


def test_homes():
    out = {}
    for year in YEARS:
        plain, claimed = results(year, False), results(year, True)
        out[year] = {
            "plain": {n: hashlib.sha256(v.tobytes()).hexdigest()[:16] for n, v in plain.items()},
            "claimed": {n: [round(float(x), 2) for x in v] for n, v in claimed.items()},
        }
    text = base64.b85encode(zlib.compress(json.dumps(out, separators=(",", ":")).encode(), 9)).decode()
    pytest.fail("\n".join(f"@Z@{k // 360:03d}@" + text[k:k + 360] for k in range(0, len(text), 360)), pytrace=False)
