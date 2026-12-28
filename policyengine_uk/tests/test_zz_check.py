"""Throwaway look at made-up homes, not for merging."""

import random

import pytest

YEARS = [2017, 2020, 2023, 2024, 2025, 2026]
# UC Regs 2013 reg 36 (NI reg 38): single <25, 25+, joint both <25, joint; child
SA = {
    2017: (251.77, 317.82, 395.20, 498.89, 277.08),
    2020: (342.72, 409.89, 488.59, 594.04, 281.25),
    2023: (292.11, 368.74, 458.51, 578.82, 315.00),
    2024: (311.68, 393.45, 489.23, 617.60, 333.33),
    2025: (316.98, 400.14, 497.55, 628.10, 339.00),
    2026: (338.58, 424.90, 528.34, 666.97, 351.88),
}
REGIONS = ["NORTH_EAST", "LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
COUPLE = {
    "m": {"is_married": True},
    "c": {"is_couple": True},
    "r": {"relation_type": "COUPLE"},
    "mS": {"is_married": True, "relation_type": "SINGLE"},
    "cU": {"is_couple": True, "is_married": False},
}
SINGLE = {
    "": {},
    "S": {"relation_type": "SINGLE"},
    "nc": {"is_couple": False},
    "nm": {"is_married": False},
}


def cap(year, region, family):
    old = year < 2023
    if region == "LONDON":
        return (23_000 if old else 25_323) if family else (15_410 if old else 16_967)
    return (20_000 if old else 22_020) if family else (13_400 if old else 14_753)


def homes(year, only_married=False, n=90):
    rng = random.Random(f"{year}-{only_married}-check")
    out = []
    for i in range(n):
        kind = rng.choice(
            ["wide", "wide", "wide", "narrow", "narrow", "loneparent", "loneparent"]
            + ["alone", "two_single", "two_homes", "two_homes", "pension", "wide3"]
        )
        elder = rng.randint(42, 64)
        gap = rng.choice([20, 21, 23])
        entries = ["m"] if only_married else list(COUPLE)
        entry = COUPLE[rng.choice(entries)]
        no = SINGLE[rng.choice(["", "nm"] if only_married else list(SINGLE))]
        second = None
        if kind == "wide":
            ages = [elder, elder - gap]
        elif kind == "wide3":  # a grown child beside them
            elder = rng.randint(56, 64)
            ages = [elder, elder - 20, rng.randint(21, 23)]
        elif kind == "narrow":
            a = rng.choice([24, 25, 33, 50])
            ages = [a, a - rng.choice([0, 1, 4])]
            if rng.random() < 0.5:
                entry = SINGLE["nm" if rng.random() < 0.5 else ""]
        elif kind == "loneparent":
            ages, entry = [elder, elder - gap], no
        elif kind == "alone":
            ages, entry = [rng.choice([24, 25, 60])], no
        elif kind == "two_single":
            ages = [elder, elder - rng.choice([1, 8, 19])]
            entry = SINGLE["nm" if only_married else rng.choice(["S", "nc"])]
        elif kind == "two_homes":
            ages = [elder, elder - gap]
            second = rng.choice([[33], [58, 37], [58, 30]])
        elif kind == "pension":
            e = rng.randint(88, 92)
            ages = [e, e - 20]
        child = kind in ("wide", "narrow", "loneparent") and rng.random() < 0.3
        ages = ages + [10] * child
        if kind == "pension":
            pay = [0] * len(ages)
            pension = [rng.choice([0, 2_600, 5_200]), rng.choice([0, 1_300, 5_200])]
        else:
            pay = [rng.choice([0, 0, 0, 1_200, 4_800, 7_200]) for _ in ages]
            pension = [0] * len(ages)
        if child:
            pay[-1] = 0
        region = rng.choice(REGIONS)
        joint = SA[year][3] * 12
        limit = cap(year, region, True)
        rent = rng.choice(
            [0, 6_000, 6_000, 15_000, 15_000, 30_000]
            + [round(limit - joint + d, 2) for d in (-0.01, 0, 0.01)]
            + [round(cap(year, region, False) - 12 * SA[year][1] + d, 2) for d in (-0.01, 0.01)]
        )
        savings = rng.choice(
            [0, 0, 0, 0, -100, 5_999.99, 6_000, 6_000.01, 6_250, 6_250.01, 16_000, 16_000.01]
        )
        if kind == "two_homes":
            rent, savings = 0, 0
        out.append(
            dict(kind=kind, ages=ages, entry=entry, pay=pay, pension=pension)
            | dict(region=region, rent=rent, savings=savings, second=second)
        )
    return out


def simulate(year, some, **kwargs):
    from policyengine_uk import Simulation

    people, units, houses = {}, {}, {}
    for i, h in enumerate(some):
        names = []
        for k, age in enumerate(h["ages"]):
            names.append(f"p{i}_{k}")
            people[names[-1]] = {
                "age": {year: age},
                "employment_income": {year: h["pay"][k]},
                "state_pension": {year: h["pension"][k]},
            }
        units[f"b{i}"] = {"members": names[:]} | {
            k: {year: v} for k, v in h["entry"].items()
        }
        if h["second"]:
            more = []
            for k, age in enumerate(h["second"]):
                more.append(f"q{i}_{k}")
                people[more[-1]] = {"age": {year: age}}
            units[f"c{i}"] = {"members": more}
            names = names + more
        houses[f"h{i}"] = {
            "members": names,
            "region": {year: h["region"]},
            "tenure_type": {year: "RENT_FROM_COUNCIL" if h["rent"] else "OWNED_OUTRIGHT"},
            "rent": {year: h["rent"]},
            "savings": {year: h["savings"]},
        }
    return Simulation(
        situation={"people": people, "benunits": units, "households": houses}, **kwargs
    )


def b36(x):
    sign, x, s = "-" * (x < 0), abs(int(x)), ""
    while x:
        x, r = divmod(x, 36)
        s = "0123456789abcdefghijklmnopqrstuvwxyz"[r] + s
    return sign + (s or "0")


def show(tag, values):
    values = [b36(round(100 * float(v))) for v in values]
    return [
        f"{tag}/{k}:" + ",".join(values[k : k + 48]) for k in range(0, len(values), 48)
    ]


@pytest.mark.parametrize("only_married", [False, True])
@pytest.mark.parametrize("year", YEARS)
def test_look(year, only_married):
    sim = simulate(year, homes(year, only_married))
    lines = []
    tag = f"{year}{'O' if only_married else 'M'}"
    for short, name in (
        ("U", "universal_credit"),
        ("P", "pension_credit"),
        ("N", "household_net_income"),
    ):
        lines += show(f"@{short}{tag}", sim.calculate(name, year))
    pytest.fail("\n".join(lines), pytrace=False)


@pytest.mark.parametrize("year", [2020, 2026])
def test_alone(year):
    """The two adults entered as single, each home in its own simulation."""
    some = [h for h in homes(year) if h["kind"] == "two_single"]
    values = [simulate(year, [h]).calculate("universal_credit", year)[0] for h in some]
    pytest.fail("\n".join(show(f"@A{year}M", values)), pytrace=False)
