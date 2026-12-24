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




OUT2 = OUT + [
    "housing_benefit_benefit_cap_reduction",
    "uc_benefit_cap_reduction_after_floor",
    "is_CTC_eligible",
]


def hand(year, cases):
    """cases: name -> dict(adults, children, person inputs, region, ...)."""
    people, benunits, households = {}, {}, {}
    for name, c in cases.items():
        members = []
        for j, (age, extra) in enumerate(c["people"]):
            people[f"{name}_{j}"] = {
                "age": {year: age},
                **{k: {year: v} for k, v in extra.items()},
            }
            members.append(f"{name}_{j}")
        benunits[name] = {
            "members": members,
            **{k: {year: v} for k, v in c.get("unit", {}).items()},
        }
        home = c.get("home", name)
        households.setdefault(
            home,
            {
                "members": [],
                "region": {year: c["region"]},
                "tenure_type": {year: c.get("tenure", "RENT_FROM_COUNCIL")},
                "rent": {year: c.get("rent", 9_000)},
            },
        )["members"] += members
    return {"people": people, "benunits": benunits, "households": households}


CARER = {"care_hours": 35, "carers_allowance_reported": 3_229.20}
LEGACY = {
    "income_support_reported": 1,
    "child_tax_credit_reported": 1,
    "housing_benefit_reported": 1,
}
OLD = {"unit": {"would_claim_uc": False}}
NEW = {"unit": {"would_claim_uc": True}}


def kids(*ages):
    return [(a, {}) for a in ages]


def cap_cases(region):
    r = {"region": region}
    five = kids(3, 4, 5, 6, 7)
    return {
        "A_uc_carer": dict(people=[(35, CARER), *five], **NEW, **r),
        "B_uc_not": dict(people=[(35, {}), *five], **NEW, **r),
        "C_couple_partner_carer": dict(
            people=[(35, LEGACY), (34, CARER), *kids(3, 4, 5, 6)], **OLD, **r
        ),
        "D_young_carer": dict(
            people=[
                (40, LEGACY),
                (17, {**CARER, "current_education": "UPPER_SECONDARY"}),
                *kids(3, 4, 5, 6),
            ],
            **OLD,
            **r,
        ),
        "E_overlap_ib": dict(
            people=[(35, {**LEGACY, **CARER, "incapacity_benefit_reported": 5_000}), *five],
            **OLD,
            **r,
        ),
        "F_aa": dict(
            people=[(35, {**LEGACY, **CARER, "attendance_allowance": 3_000}), *five],
            **OLD,
            **r,
        ),
        "G_wtc": dict(
            people=[
                (
                    35,
                    {
                        **LEGACY,
                        **CARER,
                        "working_tax_credit_reported": 1,
                        "employment_income": 5_200,
                        "weekly_hours": 16,
                    },
                ),
                *five,
            ],
            **OLD,
            **r,
        ),
        "H_single": dict(people=[(35, {**LEGACY, **CARER})], rent=16_000, **OLD, **r),
        "I_band": dict(
            people=[(35, {**LEGACY, **CARER}), *kids(3, 4, 5)], rent=7_000, **OLD, **r
        ),
        "J1_share": dict(
            people=[(35, {**LEGACY, **CARER}), *five], home=f"J{region}", **OLD, **r
        ),
        "J2_share": dict(
            people=[(45, {**CARER}), *five], home=f"J{region}", **NEW, **r
        ),
        "K_uc_couple_two_carers": dict(
            people=[(35, CARER), (36, CARER), *five], **NEW, **r
        ),
    }


def ni_cases(region):
    r = {"region": region}
    return {
        "a_esa": dict(people=[(35, {"esa_income_reported": 5_312, "housing_benefit_reported": 1})], rent=5_000, **NEW, **r),
        "b_jsa": dict(people=[(35, {"jsa_income_reported": 3_801, "housing_benefit_reported": 1})], rent=5_000, **NEW, **r),
        "c_specified": dict(
            people=[(35, {"housing_benefit_reported": 1})],
            rent=5_000,
            unit={"would_claim_uc": True, "in_specified_or_temporary_accommodation": True},
            **r,
        ),
        "d_none": dict(people=[(35, {}), *kids(4)], rent=5_000, **NEW, **r),
        "e_headline": dict(
            people=[(35, {"employment_income": 12_000, "weekly_hours": 30, "working_tax_credit_reported": 1, "child_tax_credit_reported": 1}), *kids(3, 4)],
            tenure="OWNED_OUTRIGHT",
            **NEW,
            **r,
        ),
        "f_pensioners": dict(people=[(70, {}), (71, {})], rent=5_000, **NEW, **r),
        "g_pensioner_child_hb": dict(
            people=[(70, {"child_tax_credit_reported": 1, "housing_benefit_reported": 1}), *kids(9)], rent=5_000, **NEW, **r
        ),
        "h_reports_uc": dict(people=[(35, {"universal_credit_reported": 5_000})], rent=5_000, **NEW, **r),
        "i_student": dict(people=[(40, {"child_tax_credit_reported": 1}), (17, {"universal_credit_reported": 3_000}), *kids(9)], rent=5_000, **NEW, **r),
    }


def rows(cases, year, reform=None):
    sim = Simulation(situation=hand(year, cases), **({"reform": reform} if reform else {}))
    table = np.stack(
        [np.asarray(sim.calculate(v, year, map_to="benunit"), float) for v in OUT2], 1
    )
    return np.round(table, 2).tolist()


def test_hand():
    import policyengine_core.reforms as reforms

    result = {}
    for year in (2015, 2016, 2017):
        for region in ("WALES", "LONDON", "NORTHERN_IRELAND", "UNKNOWN"):
            try:
                result[f"cap {year} {region}"] = rows(cap_cases(region), year)
            except Exception as error:
                result[f"cap {year} {region}"] = f"{type(error).__name__} {error}"[:200]
    for year in (2015, 2016, 2017, 2018):
        for region in ("WALES", "NORTHERN_IRELAND", "UNKNOWN"):
            try:
                result[f"ni {year} {region}"] = rows(ni_cases(region), year)
            except Exception as error:
                result[f"ni {year} {region}"] = f"{type(error).__name__} {error}"[:200]
    # The reform that puts the old behaviour back, over all the drawn families.
    for name in (
        "gov.dwp.universal_credit.in_operation_in_northern_ireland",
        "gov.dwp.benefit_cap_carer_exemption_in_great_britain",
    ):
        for year in (2015, 2016, 2017):
            try:
                reform = reforms.Reform.from_dict(
                    {name: {"2015-01-01.2030-12-31": True}}, country_id="uk"
                )
                sim = Simulation(situation=situation(year), reform=reform)
                columns = [
                    np.asarray(sim.calculate(v, year, map_to="benunit"), float)
                    for v in [*OUT, "household_net_income"]
                ]
                table = np.round(np.stack(columns, 1) * 100).astype(np.int64)
                n = len(UNITS)
                result[f"reform {name[8:30]} {year}"] = [
                    hashlib.sha256(table[r * n : (r + 1) * n].tobytes()).hexdigest()[:10]
                    for r in range(len(REGIONS))
                ]
            except Exception as error:
                result[f"reform {name[8:30]} {year}"] = f"{type(error).__name__}"
    text = base64.b85encode(
        zlib.compress(json.dumps(result, separators=(",", ":")).encode(), 9)
    ).decode()
    pytest.fail(
        "\n".join(
            f"Y{i // 380:03d}~{text[i : i + 380]}" for i in range(0, len(text), 380)
        ),
        pytrace=False,
    )
