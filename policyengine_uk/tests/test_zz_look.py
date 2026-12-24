"""Throwaway: compare results between two commits."""

import hashlib
from itertools import product

import numpy as np

from policyengine_uk import Simulation

AGES = [(45, 42), (42, 45), (70, 45), (45, 70), (72, 70)]
HOURS = [0, 15, 16, 24]
VARIABLES = [
    "has_own_esa_award",
    "esa_includes_support_component",
    "is_on_income_related_esa",
    "claimant_or_partner_esa_income",
    "is_housing_benefit_benefit_cap_exempt_specified_benefit",
    "is_uc_benefit_cap_exempt_specified_benefit",
    "uc_limited_capability_for_WRA",
    "housing_benefit",
    "council_tax_benefit",
    "universal_credit",
    "pension_credit",
    "winter_fuel_payment",
    "winter_heating_payment",
    "cold_weather_payment",
    "household_net_income",
]


MODES = [
    ("entered", "NORTH_EAST", False),
    ("entered", "NORTHERN_IRELAND", False),
    ("entered", "NORTH_EAST", True),
    ("both", "NORTH_EAST", False),
    ("only0", "NORTH_EAST", False),
    ("only1", "SCOTLAND", False),
    ("both", "NORTHERN_IRELAND", True),
    ("none", "NORTH_EAST", True),
]


def build(mode, region, claims_uc, components):
    people, benunits, households = {}, {}, {}
    cases = product(AGES, product(HOURS, repeat=2), (None, 0), (0, 1), components)
    for n, (ages, hours, carer, head, component) in enumerate(cases):
        m = [f"p{n}_{i}" for i in (0, 1)]
        for i in (0, 1):
            people[m[i]] = {
                "age": {2025: ages[i]},
                "is_claimant_or_partner": {2025: True},
                "is_benunit_head": {2025: i == head},
                "is_carer_for_benefits": {2025: i == carer},
                "weekly_hours": {2025: hours[i]},
                "employment_income": {2025: 520 * hours[i]},
            }
            if component is not None:
                people[m[i]]["esa_includes_support_component"] = {2025: i == component}
            if mode in ("both", f"only{i}"):
                people[m[i]]["esa_income_reported"] = {2025: 4_000 - 1_000 * i}
        kids = [f"p{n}_k{k}" for k in range(3)]
        for k in kids:
            people[k] = {"age": {2025: 8}, "is_claimant_or_partner": {2025: False}}
        benunits[f"b{n}"] = {"members": m + kids, "would_claim_uc": {2025: claims_uc}}
        if mode == "entered":
            benunits[f"b{n}"]["esa_income"] = {2025: 4_000}
        households[f"h{n}"] = {
            "members": m + kids,
            "region": {2025: region},
            "tenure_type": {2025: "RENT_FROM_COUNCIL"},
            "rent": {2025: 24_000},
            "council_tax": {2025: 1_500},
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )


def test_look():
    lines = []
    for (mode, region, uc), components in product(MODES, [(None,), (0, 1)]):
        sim = build(mode, region, uc, components)
        out = []
        for v in VARIABLES:
            x = np.round(np.asarray(sim.calculate(v, 2025), dtype=float), 2)
            out.append(f"{hashlib.sha256(x.tobytes()).hexdigest()[:5]}/{x.sum():.0f}")
        lines.append(f"{mode} {region[:9]} {uc} {components[0]} " + " ".join(out))
    kid = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2025: 55},
                    "is_claimant_or_partner": {2025: True},
                },
                "b": {
                    "age": {2025: 25},
                    "is_claimant_or_partner": {2025: False},
                    "esa_income_reported": {2025: 4_000},
                },
            },
            "benunits": {
                "x": {
                    "members": ["a", "b"],
                    "esa_income": {2025: 8_000},
                    "would_claim_uc": {2025: False},
                }
            },
            "households": {
                "h": {"members": ["a", "b"], "region": {2025: "NORTH_EAST"}}
            },
        }
    )
    lines.append(
        "outside adult: "
        + " ".join(
            str(kid.calculate(v, 2025))
            for v in [
                "has_own_esa_award",
                "claimant_or_partner_esa_income",
                "cold_weather_payment",
            ]
        )
    )
    # Both report, the head works 20 hours and only the head is in the group.
    for own in (True, False):
        people = {
            "a": {
                "age": {2025: 45},
                "is_claimant_or_partner": {2025: True},
                "weekly_hours": {2025: 20},
                "employment_income": {2025: 10_400},
                "esa_income_reported": {2025: 4_000},
                "esa_includes_support_component": {2025: own},
            },
            "b": {
                "age": {2025: 42},
                "is_claimant_or_partner": {2025: True},
                "esa_income_reported": {2025: 1_200},
                "esa_includes_support_component": {2025: False},
            },
            **{
                f"k{k}": {"age": {2025: 8}, "is_claimant_or_partner": {2025: False}}
                for k in range(3)
            },
        }
        sim = Simulation(
            situation={
                "people": people,
                "benunits": {
                    "x": {"members": list(people), "would_claim_uc": {2025: False}}
                },
                "households": {
                    "h": {
                        "members": list(people),
                        "region": {2025: "NORTH_EAST"},
                        "tenure_type": {2025: "RENT_FROM_COUNCIL"},
                        "rent": {2025: 24_000},
                    }
                },
            }
        )
        lines.append(
            f"both report, worker's component {own}: "
            + " ".join(
                f"{v}={sim.calculate(v, 2025)}"
                for v in [
                    "is_on_income_related_esa",
                    "is_housing_benefit_benefit_cap_exempt_specified_benefit",
                    "housing_benefit_pre_benefit_cap",
                    "housing_benefit",
                    "cold_weather_payment",
                ]
            )
        )
    for line in lines:
        for start in range(0, len(line), 330):
            print("LOOK", line[start : start + 330])
    raise AssertionError("look")
