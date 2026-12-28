"""Throwaway look at made-up homes, not for merging."""

import base64
import json
import random
import zlib

import pytest

YEARS = list(range(2017, 2028))
REGIONS = ["NORTH_EAST", "LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
# joint allowance a year for 25 or over, from the regulations of each year
JOINT = {
    2017: 5986.68, 2018: 5986.68, 2019: 5986.68, 2020: 7128.48, 2021: 6638.94,
    2022: 6308.64, 2023: 6945.84, 2024: 7411.20, 2025: 7537.20, 2026: 8003.64,
    2027: 8348.52,
}
COUPLE = {
    "m": {"is_married": True},
    "c": {"is_couple": True},
    "r": {"relation_type": "COUPLE"},
    "mS": {"is_married": True, "relation_type": "SINGLE"},
    "cS": {"is_couple": True, "relation_type": "SINGLE"},
    "rn": {"relation_type": "COUPLE", "is_couple": False},
}
SINGLE = {
    "S": {"relation_type": "SINGLE"},
    "n": {"is_couple": False},
    "Sn": {"relation_type": "SINGLE", "is_couple": False},
}
NONE = {"": {}, "nm": {"is_married": False}}
ENTRY = COUPLE | SINGLE | NONE
KINDS = (
    ["two_single"] * 13
    + ["single_child"] * 3
    + ["single_three", "single_pension", "single_pension", "single_mixed"]
    + ["wide"] * 14
    + ["wide_child"] * 4
    + ["wide_three"] * 3
    + ["narrow_entered"] * 6
    + ["narrow_none"] * 8
    + ["parent_grown"] * 5
    + ["alone"] * 5
    + ["pension"] * 4
    + ["mixed"] * 5
)


def caps(year, region):
    if year >= 2023:
        return (16_967, 25_323) if region == "LONDON" else (14_753, 22_020)
    return (15_410, 23_000) if region == "LONDON" else (13_400, 20_000)


def homes(year):
    rng = random.Random(f"write-3686-{year}")
    kinds = KINDS[:]
    rng.shuffle(kinds)
    out = []
    for kind in kinds:
        a = rng.randint(46, 62)
        wide = a - rng.choice([20, 21, 25])
        narrow = a - rng.choice([0, 1, 8, 15, 19])
        some = lambda d: rng.choice(list(d))
        if kind in ("wide_child", "single_child") and year == 2027:
            kind = "wide" if kind == "wide_child" else "two_single"
        ages, entry = {
            "two_single": ([a, narrow], some(SINGLE)),
            "single_child": ([a, narrow, 10], some(SINGLE)),
            "single_three": ([60, 45, 23], some(SINGLE)),
            "single_pension": ([rng.randint(74, 85), rng.randint(70, 74)], some(SINGLE)),
            "single_mixed": ([70, 52], some(SINGLE)),
            "wide": ([a, wide], some(COUPLE)),
            "wide_child": ([a, wide, 10], some(COUPLE)),
            "wide_three": ([62, 42, 22], some(COUPLE)),
            "narrow_entered": ([a, narrow], some(COUPLE)),
            "narrow_none": ([a, narrow], some(NONE)),
            "parent_grown": ([a, wide], some(SINGLE | NONE)),
            "alone": ([rng.choice([23, 24, 25, 60])], some(COUPLE | SINGLE | NONE)),
            "pension": ([rng.randint(90, 93), rng.randint(70, 72)], some(COUPLE)),
            "mixed": ([70, 45], some(COUPLE)),
        }[kind]
        pay = [rng.choice([0, 0, 0, 3_000, 6_000]) for _ in ages]
        if ages[-1] == 10:
            pay[-1] = 0
        pension = [0] * len(ages)
        if "pension" in kind:
            pay = [0, 0]
            pension = [rng.choice([0, 2_600, 5_200]), rng.choice([0, 1_300, 5_200])]
        if "mixed" in kind:
            pay = [0, rng.choice([0, 7_200])]
            pension = [rng.choice([0, 5_200]), 0]
        if year == 2021:
            pay = [0] * len(ages)
        region = rng.choice(REGIONS)
        one, two = caps(year, region)
        pound = rng.choice([-1, 0, 1])
        rent = round(
            rng.choice(
                [6_000, 9_000, 15_000, 20_000, 30_000]
                + [two - JOINT[year] + pound] * 3
                + [one - JOINT[year] + pound] * 3
            ),
            2,
        )
        if "pension" in kind or "mixed" in kind:
            rent = 6_000
        savings = 0
        if kind in ("wide", "narrow_entered", "narrow_none", "alone", "parent_grown"):
            savings = rng.choice([0, 0, 0, 6_000, 6_000.01, 8_100, 16_000, 16_000.01])
        out.append(
            dict(kind=kind, ages=ages, entry=entry, pay=pay, pension=pension)
            | dict(region=region, rent=rent, savings=savings, reverse=rng.random() < 0.5)
        )
    return out


def simulate(year, some):
    from policyengine_uk import Simulation

    people, units, houses = {}, {}, {}
    for i, h in enumerate(some):
        names = [f"p{i}_{k}" for k in range(len(h["ages"]))]
        rows = list(zip(names, h["ages"], h["pay"], h["pension"]))
        if h["reverse"]:
            rows = rows[::-1]
            names = names[::-1]
        for n, age, pay, pension in rows:
            people[n] = {
                "age": {year: age},
                "employment_income": {year: pay},
                "state_pension": {year: pension},
            }
        units[f"b{i}"] = {"members": names} | {
            k: {year: v} for k, v in ENTRY[h["entry"]].items()
        }
        houses[f"h{i}"] = {
            "members": names,
            "region": {year: h["region"]},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "rent": {year: h["rent"]},
            "savings": {year: h["savings"]},
            "council_tax": {year: 1_500},
        }
    return Simulation(
        situation={"people": people, "benunits": units, "households": houses}
    )


NAMES = {
    "U": "universal_credit",
    "P": "pension_credit",
    "H": "housing_benefit",
    "C": "council_tax_reduction",
    "N": "household_net_income",
}


def pack(tag, values):
    text = json.dumps(values, separators=(",", ":")).encode()
    text = base64.b64encode(zlib.compress(text, 9)).decode()
    parts = [text[k : k + 370] for k in range(0, len(text), 370)]
    return "\n".join(f"@@@{tag}/{k}:{part}" for k, part in enumerate(parts))


def amounts(sim, year):
    return {
        k: [round(100 * float(v)) for v in sim.calculate(name, year)]
        for k, name in NAMES.items()
    }


@pytest.mark.parametrize("year", YEARS)
def test_together(year):
    values = amounts(simulate(year, homes(year)), year)
    pytest.fail("\n" + pack(f"T{year}", values), pytrace=False)


@pytest.mark.parametrize("year", YEARS)
def test_each_alone(year):
    some = [h for h in homes(year) if h["kind"].startswith(("two_", "single_"))]
    each = [amounts(simulate(year, [h]), year) for h in some]
    values = {k: [one[k][0] for one in each] for k in NAMES}
    pytest.fail("\n" + pack(f"A{year}", values), pytrace=False)
