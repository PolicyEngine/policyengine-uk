"""Throwaway comparison table over made-up families. Not for merging."""

import base64
import hashlib
import json
import random
import zlib

import numpy as np
import pytest

from policyengine_uk import Simulation

REGIONS = ["NORTHERN_IRELAND", "WALES", "SCOTLAND", "LONDON", "NORTH_EAST"]
OUT = [
    "claims_universal_credit",
    "universal_credit_pre_benefit_cap",
    "universal_credit",
    "child_tax_credit",
    "working_tax_credit",
    "income_support",
    "jsa_income",
    "esa_income",
    "housing_benefit_pre_benefit_cap",
    "housing_benefit",
    "pension_credit",
    "child_benefit",
    "carers_allowance",
    "benefit_cap_reduction",
    "benefit_cap_welfare_benefits",
    "uc_benefit_cap_welfare_benefits",
    "is_uc_benefit_cap_exempt",
    "is_housing_benefit_benefit_cap_exempt",
    "uc_carer_element",
]


def families():
    rng = random.Random(3362)
    units = []
    for i in range(48):  # each made-up family is put in every region
        n = rng.choice([1, 1, 2])
        route = rng.choice(["uc", "legacy", "legacy", "none", "mixed"])
        unit = dict(
            i=i,
            adults=[
                rng.choice([18, 24, 25, 35, 45, 60, 64, 65, 66, 70, 85])
                for _ in range(n)
            ],
            children=[rng.randint(0, 17) for _ in range(rng.choice([0, 1, 2, 3, 5, 6]))],
            pay=rng.choice([0, 0, 0, 1, 5_000, 6_420, 12_000, 30_000]),
            self_employed=rng.choice([0, 0, 0, 0, -3_000, 4_000]),
            hours=rng.choice([0, 15, 16, 24, 30, 40]),
            route=route,
            carer=rng.choice([None, None, 0, 0, n - 1, "child"]),
            tenure=rng.choice(["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"]),
            rent=rng.choice([0, 5_000, 9_000, 20_000]),
            savings=rng.choice([0, 0, 6_000, 16_000, 16_001]),
            shared=rng.random() < 0.2,
            attendance=rng.random() < 0.07,
        )
        units.append(unit)
    return units


UNITS = families()


def situation(year):
    people, benunits, households, order = {}, {}, {}, []
    for region in REGIONS:
        for u in UNITS:
            key = f"{region}{u['i']}"
            members = []
            legacy = u["route"] in ("legacy", "mixed")
            for j, age in enumerate(u["adults"]):
                p = {"age": {year: age}}
                if j == 0:
                    p["employment_income"] = {year: u["pay"]}
                    p["self_employment_income"] = {year: u["self_employed"]}
                    p["weekly_hours"] = {year: u["hours"]}
                    for name in [
                        "working_tax_credit_reported",
                        "child_tax_credit_reported",
                        "housing_benefit_reported",
                    ]:
                        p[name] = {year: 1 if legacy else 0}
                    third = u["i"] % 3
                    p["income_support_reported"] = {year: legacy and third == 0}
                    p["jsa_income_reported"] = {year: legacy and third == 1}
                    p["esa_income_reported"] = {year: legacy and third == 2}
                    p["universal_credit_reported"] = {
                        year: 5_000 if u["route"] in ("uc", "mixed") else 0
                    }
                    if u["attendance"]:
                        p["attendance_allowance"] = {year: 3_000}
                if u["carer"] == j:
                    p["care_hours"] = {year: 35}
                    p["carers_allowance_reported"] = {year: 3_229.20}
                people[f"{key}a{j}"] = p
                members.append(f"{key}a{j}")
            for j, age in enumerate(u["children"]):
                p = {"age": {year: age}}
                if u["carer"] == "child" and age >= 16:
                    p["care_hours"] = {year: 35}
                    p["carers_allowance_reported"] = {year: 3_229.20}
                people[f"{key}c{j}"] = p
                members.append(f"{key}c{j}")
            benunits[key] = {
                "members": members,
                "would_claim_uc": {year: u["route"] != "legacy"},
            }
            order.append(key)
            home = key
            if u["shared"] and u["i"]:
                home = f"{region}{u['i'] - 1}"
                while home not in households:
                    home = f"{region}{int(home[len(region):]) - 1}"
            households.setdefault(
                home,
                {
                    "members": [],
                    "region": {year: region},
                    "tenure_type": {year: u["tenure"]},
                    "rent": {year: u["rent"]},
                    "savings": {year: u["savings"]},
                },
            )["members"] += members
    return {"people": people, "benunits": benunits, "households": households}


def test_table():
    lines, raw = [], []
    for year in [2014, *range(2015, 2028)]:
        try:
            sim = Simulation(situation=situation(year))
            columns = [
                np.asarray(sim.calculate(v, year, map_to="benunit"), float) for v in OUT
            ]
            net = np.asarray(
                sim.calculate("household_net_income", year, map_to="benunit"), float
            )
        except Exception as error:
            lines.append(f"{year} {type(error).__name__} {str(error)[:150]}")
            continue
        table = np.round(np.stack([*columns, net], 1) * 100).astype(np.int64)
        for r, region in enumerate(REGIONS):
            part = table[r * len(UNITS) : (r + 1) * len(UNITS)]
            digest = hashlib.sha256(part.tobytes()).hexdigest()[:10]
            lines.append(
                f"D {year} {region} {digest} uc={part[:, 2].sum() / 100:.0f} "
                f"net={part[:, -1].sum() / 100:.0f}"
            )
        if year in (2015, 2016, 2017):
            raw.append(table.T.tolist())
    text = base64.b85encode(
        zlib.compress(json.dumps(raw, separators=(",", ":")).encode(), 9)
    ).decode()
    parts = [text[i : i + 380] for i in range(0, len(text), 380)]
    out = [" | ".join(lines[i : i + 4]) for i in range(0, len(lines), 4)]
    out += [f"Z{i:03d}~{p}" for i, p in enumerate(parts)]
    pytest.fail("\n".join(out), pytrace=False)
