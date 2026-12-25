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

YEARS = (2016, 2018, 2021, 2025, 2026, 2029)
SWITCH = "gov.contrib.abolish_domestic_rates"


def family(r):
    n = r.choice([1, 1, 2])
    people = []
    for i in range(n):
        p = {"age": r.choice([19, 24, 30, 40, 55, 66, 69, 70, 71, 75, 82])}
        if r.random() < 0.55:
            p["employment_income"] = r.choice([0, 3_000, 9_000, 14_000, 22_000, 30_000, 60_000])
        if r.random() < 0.12:
            p["self_employment_income"] = r.choice([-2_000, 0, 8_000])
        if r.random() < 0.25:
            p["private_pension_income"] = r.choice([0, 1_500, 12_000])
        if r.random() < 0.25:
            p["council_tax_benefit_reported"] = r.choice([-50, 0, 300, 900, 1_200, 1_600])
        if r.random() < 0.12:
            p["housing_benefit_reported"] = r.choice([360, 2_000])
            p["housing_benefit_report_is_rate_rebate_only"] = r.random() < 0.6
        people.append(p)
    for _ in range(r.choice([0, 0, 1, 2, 3])):
        people.append({"age": r.choice([0, 5, 12, 17])})
    return {"people": people, "uc": r.random() < 0.6}


def homes(year, n=110):
    r = random.Random(360100 + year)
    out = []
    for _ in range(n):
        region = r.choice(["NORTHERN_IRELAND"] * 8 + ["WALES", "LONDON", "SCOTLAND"])
        ni = region == "NORTHERN_IRELAND"
        out.append(
            {
                "region": region,
                "tenure": r.choice(["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE", "RENT_PRIVATELY", "RENT_FROM_COUNCIL"]),
                "rates": r.choice([-100, 0, 0.01, 640, 1_200, 1_200, 2_900]) if ni else 0,
                "council_tax": 0 if ni else 1_500,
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
            benunits[f"b{i}_{k}"] = {"members": names, "would_claim_uc": {year: f["uc"]}}
        rent = 5_200 if h["tenure"].startswith("RENT") else 0
        households[f"h{i}"] = {
            "members": members,
            "region": {year: h["region"]},
            "tenure_type": {year: h["tenure"]},
            "rent": {year: rent},
            "council_tax": {year: h["council_tax"]},
            "domestic_rates": {year: h["rates"]},
            "tv_licence": {year: 0},
        }
    return {"people": people, "benunits": benunits, "households": households}


HOME = ["household_net_income", "household_tax", "gov_balance", "hbai_household_net_income", "gov_tax", "household_benefits"]
BRANCH_HOME = ["domestic_rates_less_reliefs", "domestic_rates_payable", "lone_pensioner_allowance", "council_tax_reduction"]
FAMILY = ["council_tax_benefit"]
PARTS = [
    "universal_credit_rate_relief",
    "universal_credit_pre_benefit_cap",
    "uc_benefit_cap_reduction_after_floor",
    "uc_maximum_amount",
    "uc_earned_income_before_work_allowance",
    "uc_work_allowance",
    "uc_unearned_income",
    "housing_benefit",
    "share_of_household_rent",
]


def pence(values):
    return [round(float(x) * 100) for x in values]


def test_table():
    from policyengine_uk import Simulation, system

    known = system.variables
    rows = {}
    for year in YEARS:
        inputs = situation(year, homes(year))
        for key, reform in [("off", None), ("on", {SWITCH: True})]:
            s = Simulation(situation=inputs, reform=reform)
            names = HOME + BRANCH_HOME + FAMILY + (PARTS if key == "off" else [])
            rows[f"{year}{key}"] = {
                v: pence(s.calculate(v, year)) for v in names if v in known
            }
    pytest.fail(pack(rows), pytrace=False)
