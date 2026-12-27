"""The drawn homes. Pure Python, so the test run and the hand rule read the same draw."""
import random

PLACES = {
    "WALES": ("WALES", "WALES", "CARDIFF"),
    "SCOTLAND": ("SCOTLAND", "SCOTLAND", "CITY_OF_EDINBURGH"),
    "LEEDS": ("ENGLAND", "YORKSHIRE", "LEEDS"),
    "MERTON": ("ENGLAND", "LONDON", "MERTON"),
    "KINGSTON": ("ENGLAND", "LONDON", "KINGSTON_UPON_THAMES"),
    "NEWHAM": ("ENGLAND", "LONDON", "NEWHAM"),
    "WESTMINSTER": ("ENGLAND", "LONDON", "WESTMINSTER"),
    "OXFORD": ("ENGLAND", "SOUTH_EAST", "OXFORD"),
}
YEARS = range(2018, 2028)
PER_YEAR = 300
PAYS = ["none", "adp", "cdp", "pip", "aa", "dla", "afip", "blind"]
KINDS = ["ordinary", "smi", "carer", "apprentice", "assistant", "student", "smi_not_entered"]
JOBS = [(0, 0), (8_000, 10), (9_000, 20), (20_000, 35), (30_000, 35), (45_000, 40)]


def homes(year):
    r = random.Random(3453 * year)
    out = []
    for _ in range(PER_YEAR):
        place = r.choice(list(PLACES))
        age = 70 if place == "LEEDS" else r.choice([40, 70])
        partner = r.random() < 0.3
        pay = r.choices(PAYS, [25, 28, 22, 6, 5, 5, 5, 4])[0]
        if pay == "aa" and age == 40:
            pay = "none"
        others = []
        for _ in range(r.choice([1, 1, 2])):
            kind = r.choices(KINDS, [40, 20, 15, 8, 3, 7, 7])[0]
            job = r.choice(JOBS[:3]) if kind in ("apprentice", "student") else r.choice(JOBS)
            others.append((kind, r.randint(20, 38), *job))  # younger than the applicant, whom the model takes to be the oldest
        out.append(dict(place=place, age=age, partner=partner, pay=pay,
                        holder="partner" if partner and r.random() < 0.4 else "parent",
                        others=others, rents=r.random() < 0.5))
    return out


def twins():
    """A home with no other adult for each scheme: the reduction before any deduction."""
    return [dict(place=p, age=a, partner=False, pay="none", holder="parent", others=[], rents=False)
            for p in PLACES for a in (40, 70) if (p, a) != ("LEEDS", 40)]

import base64
import json
import os
import zlib

from policyengine_uk import Simulation

PAY = {
    "adp": ("adp_daily_living", 4_000), "cdp": ("cdp_care", 4_000), "pip": ("pip_dl", 4_000),
    "aa": ("attendance_allowance", 4_000), "dla": ("dla_sc", 4_000),
    "afip": ("armed_forces_independence_payment", 4_000), "blind": ("is_blind", True),
}
CATEGORY = "council_tax_liability_disregard_category"


def situation(rows, year):
    people, families, households = {}, {}, {}
    for i, h in enumerate(rows):
        parent = {"age": h["age"], "is_claimant_or_partner": True}
        people[f"parent{i}"] = parent
        mine = [f"parent{i}"]
        if h["partner"]:
            people[f"partner{i}"] = {"age": h["age"] - 1, "is_claimant_or_partner": True}
            mine.append(f"partner{i}")
        if h["pay"] != "none":
            name, amount = PAY[h["pay"]]
            people[f"{h['holder']}{i}"][name] = amount
        zero = dict(would_claim_uc=False, income_support=0, jsa_income=0, esa_income=0)
        families[f"family{i}"] = {"members": mine, "would_claim_uc": False}
        members = list(mine)
        for j, (kind, age, pay, hours) in enumerate(h["others"]):
            q = {"age": age, "employment_income": pay, "weekly_hours": hours, "current_education": "NOT_IN_EDUCATION"}
            if kind == "smi":
                q[CATEGORY] = "SEVERELY_MENTALLY_IMPAIRED"
            if kind == "carer":
                q["has_other_council_tax_discount_disregard"] = True
            if kind in ("apprentice", "assistant", "student"):
                q[CATEGORY] = "STUDENTS_ETC"
            if kind == "student":
                q["current_education"] = "TERTIARY"
            people[f"other{i}_{j}"] = q
            families[f"other_family{i}_{j}"] = {"members": [f"other{i}_{j}"], **zero}
            members.append(f"other{i}_{j}")
        country, region, area = PLACES[h["place"]]
        households[f"home{i}"] = {"members": members, "country": country, "region": region, "local_authority": area,
                                  "council_tax": 2_000, "tenure_type": "RENT_FROM_COUNCIL" if h["rents"] else "OWNED_OUTRIGHT",
                                  "rent": 6_000 if h["rents"] else 0, "savings": 0}
    for groups in (people, families, households):
        for g in groups.values():
            for k in list(g):
                if k != "members":
                    g[k] = {year: g[k]}
    return {"people": people, "benunits": families, "households": households}


def scale(p):
    return [[float(x) for x in p.thresholds], [float(x) for x in p.amounts]]


def test_drawn_homes(capfd):
    result = {}
    for year in YEARS:
        rows = homes(year) + twins()
        sim = Simulation(situation=situation(rows, year))
        red = sim.calculate("council_tax_reduction", year, map_to="household")
        hb = sim.calculate("housing_benefit", year, map_to="household")
        uc = sim.calculate("universal_credit", year, map_to="household")
        la = sim.tax_benefit_system.parameters(f"{year}-06-01").gov.local_authorities
        scales = {
            "PENSIONER": la.england.council_tax_reduction.pensioners.non_dep_deduction.amount,
            "WALES": la.wales.council_tax_reduction.non_dep_deduction.amount,
            "SCOTLAND": la.scotland.council_tax_reduction.non_dep_deduction.amount,
            "MERTON": la.merton.council_tax_reduction.non_dep_deduction.amount,
            "KINGSTON": la.kingston_upon_thames.council_tax_reduction.non_dep_deduction.amount,
            "NEWHAM": la.newham.council_tax_reduction.non_dep_deduction.amount,
            "WESTMINSTER": la.westminster.council_tax_reduction.non_dep_deduction.amount,
            "OXFORD": la.oxford.council_tax_reduction.non_dep_deduction.amount,
        }
        result[year] = dict(ctr=[round(float(x) * 100) for x in red], hb=[round(float(x) * 100) for x in hb],
                            uc=round(float(uc.sum()) * 100), scales={k: scale(v) for k, v in scales.items()})
    text = base64.b64encode(zlib.compress(json.dumps(result, separators=(",", ":")).encode(), 9)).decode()
    parts = [text[i : i + 360] for i in range(0, len(text), 360)]
    with capfd.disabled():
        os.write(2, ("\n" + "".join(f"@P {n:03d}/{len(parts)} {x}\n" for n, x in enumerate(parts))).encode())
