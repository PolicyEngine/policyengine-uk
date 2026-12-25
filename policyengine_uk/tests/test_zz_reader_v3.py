import base64, json, zlib


def pack(rows):
    """Lines short enough for the log, read back by unpack."""
    text = base64.b85encode(zlib.compress(json.dumps(rows, separators=(",", ":")).encode(), 9)).decode()
    # Keep blanks and log filters away from the payload.
    lines = [f"Z|{i:03d}|{text[k:k+380]}" for i, k in enumerate(range(0, len(text), 380))]
    assert len(lines) <= 80, len(lines)
    return "T\n" + "\n".join(lines)
import random

import pytest

YEARS = (2016, 2019, 2023, 2024, 2025, 2026, 2028)
AREAS = [("LONDON", "MERTON")] * 4 + [("LONDON", "NEWHAM")] * 4 + [
    ("LONDON", "KINGSTON_UPON_THAMES")
] * 4 + [
    ("LONDON", "WESTMINSTER"),
    ("SOUTH_EAST", "OXFORD"),
    ("WALES", "CARDIFF"),
    ("SCOTLAND", "GLASGOW_CITY"),
    ("NORTHERN_IRELAND", "BELFAST"),
]


def adult(r, worker):
    p = {"age": r.choice([22, 24, 30, 35, 41, 50, 66, 70])}
    if worker:
        p["weekly_hours"] = r.choice([0, 10, 15.9, 16, 16, 20, 30, 35, 37])
        p["employment_income"] = r.choice([0, 1_800, 6_000, 12_000, 12_570, 19_000, 27_000, 34_000])
        if r.random() < 0.3:
            p["self_employment_income"] = r.choice([-12_000, -500, -0.5, 0, 0.5, 1_800, 9_000, 20_000])
    if r.random() < 0.25:
        p["personal_pension_contributions"] = r.choice([600, 3_600, 9_000])
    if r.random() < 0.2:
        p["private_pension_income"] = r.choice([4_000, 11_000])
    if r.random() < 0.12:
        p["is_disabled_for_benefits"] = True
        p["pip_dl_category"] = "STANDARD"
    if r.random() < 0.08:
        p["childcare_expenses"] = r.choice([-100, 2_600, 20_000])
    return p


def family(r):
    kind = r.choice(["lone", "lone", "couple", "couple", "single"])
    people = [adult(r, True)]
    if kind == "couple":
        people.append(adult(r, r.random() < 0.7))
    if kind != "single":
        for _ in range(r.choice([1, 1, 2, 2, 3])):
            c = {"age": r.choice([0, 3, 7, 11, 14, 14.9, 15, 16, 17])}
            if r.random() < 0.7:
                c["childcare_expenses"] = r.choice([0, 500, 2_600, 9_100, 9_100.52, 15_600, -50])
            people.append(c)
    return {"people": people, "uc": r.random() < 0.2}


def homes(year, n=130):
    r = random.Random(351300 + year)
    out = []
    for _ in range(n):
        region, area = r.choice(AREAS)
        out.append(
            {
                "region": region,
                "area": area,
                "bill": r.choice([0, 900, 1_500, 2_400]),
                "families": [family(r) for _ in range(r.choice([1, 1, 1, 2]))],
            }
        )
    return out


def situation(year, drawn):
    people, benunits, households = {}, {}, {}
    for i, h in enumerate(drawn):
        members = []
        for k, f in enumerate(h["families"]):
            names = []
            for j, p in enumerate(f["people"]):
                name = f"p{i}_{k}_{j}"
                people[name] = {key: {year: v} for key, v in p.items()}
                names.append(name)
            members += names
            benunits[f"b{i}_{k}"] = {
                "members": names,
                "would_claim_uc": {year: f["uc"]},
                "would_claim_council_tax_reduction": {year: True},
            }
        households[f"h{i}"] = {
            "members": members,
            "region": {year: h["region"]},
            "local_authority": {year: h["area"]},
            "council_tax": {year: h["bill"]},
            "tv_licence": {year: 0},
        }
    return {"people": people, "benunits": benunits, "households": households}


FAMILY = [
    "council_tax_benefit",
    "council_tax_reduction_applicable_income",
    "council_tax_reduction_applicable_amount",
    "council_tax_reduction_working_age_earnings_disregard",
    "council_tax_reduction_working_age_childcare_deduction",
    "council_tax_reduction_working_age_earned_income",
    "universal_credit",
]
REFORM = {
    "gov.local_authorities.merton.council_tax_reduction.working_age.earnings_disregard.childcare_one_child": 100,
    "gov.hmrc.income_tax.allowances.personal_allowance.amount": 10_000,
}


def test_table():
    from policyengine_uk import Simulation

    rows = {}
    for key, year, reform in [(str(y), y, None) for y in YEARS] + [("2026r", 2026, REFORM)]:
        s = Simulation(situation=situation(year, homes(year)), reform=reform)
        rows[key] = [
            [round(float(x) * 100) for x in s.calculate(v, year)] for v in FAMILY
        ] + [[round(float(x) * 100) for x in s.calculate("household_net_income", year)]]
    pytest.fail(pack(rows), pytrace=False)
